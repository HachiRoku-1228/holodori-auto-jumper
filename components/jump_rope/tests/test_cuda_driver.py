"""Driver resource ownership tests without loading CUDA or touching the game."""
import ctypes as C
from types import SimpleNamespace
import numpy as np
import pytest
from cuda_driver import Buffer,CudaDriver

def test_context_is_popped_on_exception_and_primary_reference_released_once():
    d=object.__new__(CudaDriver);d.context=C.c_void_p(12);d.device=0;d.closed=False
    calls=[];d.call=lambda name,*_:calls.append(name)
    with pytest.raises(ValueError):
        with d.current():raise ValueError('body')
    assert calls==['cuCtxPushCurrent_v2','cuCtxPopCurrent_v2']
    d.close();d.close();assert calls.count('cuDevicePrimaryCtxRelease_v2')==1
    with pytest.raises(RuntimeError,match='closed'):
        with d.current():pass

def test_partial_pinned_allocation_frees_device_buffer():
    calls=[]
    def call(name,*args):
        calls.append(name)
        if name=='cuMemAlloc_v2':args[0]._obj.value=1234
        if name=='cuMemHostAlloc':raise RuntimeError('host allocation failed')
    with pytest.raises(RuntimeError,match='host allocation'):
        Buffer(SimpleNamespace(call=call),(1,3,4,4),np.float32)
    assert calls==['cuMemAlloc_v2','cuMemHostAlloc','cuMemFree_v2']

def test_pinned_numpy_view_dimensions_and_idempotent_free():
    backing=C.create_string_buffer(48);calls=[]
    def call(name,*args):
        calls.append(name)
        if name=='cuMemAlloc_v2':args[0]._obj.value=2345
        if name=='cuMemHostAlloc':args[0]._obj.value=C.addressof(backing)
    b=Buffer(SimpleNamespace(call=call),(2,2,3),np.float32)
    assert b.nbytes==48 and b.array.shape==(2,2,3)
    b.array.fill(.25);assert np.all(b.array==.25)
    b.close();b.close()
    assert calls.count('cuMemFree_v2')==calls.count('cuMemFreeHost')==1

def test_host_buffer_still_freed_if_device_free_fails():
    backing=C.create_string_buffer(12);calls=[]
    def call(name,*args):
        calls.append(name)
        if name=='cuMemAlloc_v2':args[0]._obj.value=2345
        if name=='cuMemHostAlloc':args[0]._obj.value=C.addressof(backing)
        if name=='cuMemFree_v2':raise RuntimeError('free failure')
    b=Buffer(SimpleNamespace(call=call),(12,),np.uint8)
    with pytest.raises(RuntimeError):b.close()
    assert calls[-1]=='cuMemFreeHost'

def test_inference_source_contains_no_torch_imports():
    from pathlib import Path
    import ast
    component = Path(__file__).parents[1]
    runtime_files = [component / name for name in ('cuda_driver.py', 'detector.py', 'model_runtime.py')]
    runtime_files.append(component.parents[1] / 'holodori/accelerator.py')
    for path in runtime_files:
        tree=ast.parse(path.read_text(encoding='utf-8'))
        for node in ast.walk(tree):
            if isinstance(node,ast.Import):assert all(x.name.split('.')[0]!='torch' for x in node.names)
            if isinstance(node,ast.ImportFrom):assert not (node.module or '').startswith('torch')


def test_cuda_driver_detects_optional_graph_symbols():
    required = [
        'cuInit', 'cuDriverGetVersion', 'cuDeviceGetCount', 'cuDeviceGet', 'cuDeviceGetName',
        'cuDeviceGetAttribute', 'cuDevicePrimaryCtxRetain', 'cuDevicePrimaryCtxRelease_v2',
        'cuCtxPushCurrent_v2', 'cuCtxPopCurrent_v2', 'cuStreamCreate', 'cuStreamDestroy_v2',
        'cuStreamSynchronize', 'cuMemAlloc_v2', 'cuMemFree_v2', 'cuMemHostAlloc', 'cuMemFreeHost',
        'cuMemcpyHtoDAsync_v2', 'cuMemcpyDtoHAsync_v2', 'cuModuleLoadData', 'cuModuleUnload',
        'cuModuleGetFunction', 'cuLaunchKernel',
    ]
    graph_syms = [
        'cuStreamBeginCapture_v2', 'cuStreamEndCapture', 'cuGraphInstantiateWithFlags',
        'cuGraphLaunch', 'cuGraphExecDestroy', 'cuGraphDestroy',
    ]

    class FakeFn:
        argtypes = None
        restype = None
        def __call__(self, *args):
            if len(args) >= 1 and hasattr(args[0], '_obj'):
                pass
            return 0

    class FakeLib:
        def __init__(self, include_graph=True):
            for s in required:
                setattr(self, s, FakeFn())
            if include_graph:
                for s in graph_syms:
                    setattr(self, s, FakeFn())
            def _get_count(ptr_count):
                ptr_count._obj.value = 1
                return 0
            def _get_attr(ptr_val, attr, _dev):
                ptr_val._obj.value = 8 if attr == 75 else 9
                return 0
            def _ctx_retain(ptr_ctx, _dev):
                ptr_ctx._obj.value = 123
                return 0
            self.cuDeviceGetCount = _get_count
            self.cuDeviceGetAttribute = _get_attr
            self.cuDevicePrimaryCtxRetain = _ctx_retain

    d_with = CudaDriver(device=0, library=FakeLib(include_graph=True))
    assert d_with.has_graph_api is True
    d_with.close()

    d_without = CudaDriver(device=0, library=FakeLib(include_graph=False))
    assert d_without.has_graph_api is False
    d_without.close()


def test_rope_detector_cuda_graph_lifecycle_and_fallback():
    import contextlib
    import threading
    from model_runtime import RopeDetector

    def make_fake_detector(*, fail_capture=False):
        calls = []
        det = object.__new__(RopeDetector)
        det._lock = threading.RLock()
        det.closed = False
        det._use_cuda_graph = True
        det._graph_exec = C.c_void_p()
        det._warmed_once = False
        det._graph_attempted = False
        det.cuda_graph_active = False
        det.cuda_graph_error = None
        det.size = (384, 640)
        det.confidence = 0.15
        det.classes = (0, 1)
        det.input_name = 'images'
        det.output_name = 'output0'
        det.packed_bgr = np.empty((384, 640, 3), np.uint8)
        det.stream = C.c_void_p(11)

        out_arr = np.zeros((1, 300, 6), dtype=np.float32)
        out_arr[0, 0] = [100.0, 150.0, 500.0, 200.0, 0.9, 0.0]

        class FakeDriver:
            has_graph_api = True
            context = C.c_void_p(22)
            @contextlib.contextmanager
            def current(self):
                yield
            def call(self, name, *args):
                calls.append(name)
                if name == 'cuStreamEndCapture':
                    args[1]._obj.value = 33
                elif name == 'cuGraphInstantiateWithFlags':
                    if fail_capture:
                        raise RuntimeError('instantiate failed')
                    args[0]._obj.value = 44
            def close(self):
                calls.append('driver_close')

        class FakeContext:
            def execute_async_v3(self, stream_handle):
                calls.append('execute_async_v3')
                return True

        class FakePrep:
            def launch(self, *_args):
                calls.append('preprocessor_launch')
            def close(self):
                pass

        det.driver = FakeDriver()
        det.context = FakeContext()
        det.engine = object()
        det.trt_runtime = object()
        det.preprocessor = FakePrep()
        det.rgb = SimpleNamespace(device=C.c_uint64(1), host=C.c_void_p(2), nbytes=10,
                                  array=np.empty((384, 640, 3), np.uint8), close=lambda: None)
        det.buffers = {
            'images': SimpleNamespace(device=C.c_uint64(3), host=C.c_void_p(4), nbytes=10,
                                      array=np.empty((1, 3, 384, 640), np.float32), close=lambda: None),
            'output0': SimpleNamespace(device=C.c_uint64(5), host=C.c_void_p(6), nbytes=10,
                                       array=out_arr, close=lambda: None),
        }
        return det, calls

    frame = np.zeros((540, 960, 3), np.uint8)

    # Normal capture + graph replay + cleanup
    det, calls = make_fake_detector(fail_capture=False)
    d1, tm1 = det.observe(frame)
    assert len(d1) == 1 and det.cuda_graph_active is False and 'execute_async_v3' in calls
    assert all(isinstance(v, float) for v in tm1.values())

    calls.clear()
    d2, _ = det.observe(frame)
    assert len(d2) == 1 and det.cuda_graph_active is True
    assert 'cuStreamBeginCapture_v2' in calls and 'cuGraphLaunch' in calls

    calls.clear()
    d3, _ = det.observe(frame)
    assert len(d3) == 1 and 'cuGraphLaunch' in calls and 'execute_async_v3' not in calls

    calls.clear()
    det.close()
    assert 'cuGraphExecDestroy' in calls and det.cuda_graph_active is False

    # Capture failure falls back cleanly to eager path
    det_fb, calls_fb = make_fake_detector(fail_capture=True)
    det_fb.observe(frame)
    calls_fb.clear()
    d2_fb, _ = det_fb.observe(frame)
    assert len(d2_fb) == 1 and det_fb.cuda_graph_active is False
    assert 'instantiate failed' in (det_fb.cuda_graph_error or '')
    assert 'cuGraphDestroy' in calls_fb and 'execute_async_v3' in calls_fb and 'cuGraphLaunch' not in calls_fb
    calls_fb.clear()
    det_fb.observe(frame)
    assert 'execute_async_v3' in calls_fb and 'cuStreamBeginCapture_v2' not in calls_fb
    det_fb.close()
