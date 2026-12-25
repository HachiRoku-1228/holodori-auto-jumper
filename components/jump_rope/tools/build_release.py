"""Build the DirectML program; optional NVIDIA libraries stay outside the core."""
from importlib.util import find_spec
from pathlib import Path
import argparse,subprocess,sys

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--distpath',default='dist')
    parser.add_argument('--name',default='Holodori-Auto-Jumper')
    args=parser.parse_args()
    distpath=str(Path(args.distpath).resolve())
    root=Path(__file__).resolve().parents[1]
    repo_root=root.parents[1]
    # Optional TensorRT imports stdlib modules dynamically. Keep the interpreter
    # complete without embedding training frameworks or NVIDIA libraries.
    excluded_stdlib={'antigravity','this','idlelib','turtledemo','turtle','ensurepip','venv','test'}
    standard=[]
    for name in sorted(sys.stdlib_module_names):
        if name in excluded_stdlib or name.startswith(('_test','__')):
            continue
        # sys.stdlib_module_names also lists modules unavailable on this platform.
        if find_spec(name) is not None:
            standard.extend(['--hidden-import',name])
    extra_hidden = [
        'holodori', 'holodori.accelerator',
        'controller', 'controller.kalman_phase', 'controller.phase',
        'controller.decision', 'controller.fsm_policy', 'controller.policy',
        'controller.floor', 'controller.landing', 'controller.actor_landing',
        'controller.speed', 'controller.state', 'controller.unlock',
        'turner_vfx', 'preflight', 'cuda_driver', 'timing_control', 'score_limit',
        'ring_diagnostics', 'session_diagnostics', 'diagnostics',
    ]
    for name in extra_hidden:
        standard.extend(['--hidden-import', name])
    models=[]
    for file in (root/'models').iterdir():
        if file.suffix in ('.onnx','.json','.txt') and file.name!='engine-device.json':
            models.extend(['--add-data',str(file)+';models'])
    extra_data=[]
    if (repo_root/'LICENSES.md').is_file():
        extra_data.extend(['--add-data',str(repo_root/'LICENSES.md')+';.'])
    subprocess.run([sys.executable,'-m','PyInstaller','--noconfirm','--clean','--onedir','--windowed',
        '--distpath',distpath,'--name',args.name,'--paths',str(repo_root),
        '--hidden-import','win32timezone',
        '--hidden-import','dxcam','--collect-binaries','onnxruntime',
        '--exclude-module','torch','--exclude-module','tensorrt',
        '--exclude-module','tensorrt_bindings','--exclude-module','tensorrt_libs',
        '--exclude-module','ultralytics',
        '--exclude-module','onnx','--exclude-module','pandas','--exclude-module','scipy',
        '--exclude-module','matplotlib','--exclude-module','IPython',
        '--icon','assets/jump-rope.ico','--version-file','assets/version_info.txt',
        '--add-data','assets;assets',*models,'--add-data','LICENSE;.',
        '--add-data','NOTICE.md;.','--add-data','third_party;third_party',
        *extra_data,*standard,'main_ui.py'],cwd=root,check=True)
if __name__=='__main__':main()
