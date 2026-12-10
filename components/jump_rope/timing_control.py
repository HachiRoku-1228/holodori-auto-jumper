"""Continuous time offset around the default event-prediction policy."""
from collections import deque
import json
import math
import os
from pathlib import Path
import statistics

DEFAULT_TIMING_POSITION=.5
MAX_OFFSET_MS=40.

REF_CONTROL_MS=2.8
REF_FRAME_DT_MS=18.0
CAPTURE_STALENESS_BIAS_MS={'dxgi':0.0,'mss':6.0,'screen':6.0,'printwindow':6.0}
AUTO_LATENCY_DEADBAND_MS=1.5
AUTO_LATENCY_MIN_MS=-8.0
AUTO_LATENCY_MAX_MS=20.0

def validate_timing_position(position):
    if type(position) not in (int,float) or not math.isfinite(position) or not 0<=position<=1:
        raise ValueError('Jump timing must be a finite slider position from 0 to 1')
    return float(position)
def offset_ms(position):
    # Negative means earlier; positive means later, matching the visible scale.
    return (validate_timing_position(position)-.5)*2*MAX_OFFSET_MS
def control_config(position=DEFAULT_TIMING_POSITION,*,backend=None):
    cfg=json.loads((Path(__file__).resolve().parent/'models/control.json').read_text(encoding='utf-8'))
    cfg['frame_validity_ms']=None
    cfg['native_input_headroom_ms']=0
    delay=offset_ms(position)
    cfg['floor_lead_ms']-=delay;cfg['arc_lead_ms']-=delay
    return cfg


class AutoLatencyCompensator:
    """Adapt lead_ms to host control CPU overhead, frame sampling period, and capture staleness."""

    def __init__(self,*,enabled=None,capture_backend='dxgi',window=60,min_samples=20,update_interval=15,alpha=.15):
        if enabled is None:
            enabled=os.environ.get('JUMPROPE_AUTO_LATENCY','1').strip().lower() not in ('0','false','off','no')
        self.enabled=bool(enabled)
        self.window=int(window)
        self.min_samples=int(min_samples)
        self.update_interval=int(update_interval)
        self.alpha=float(alpha)
        self._ctrl_ms=deque(maxlen=self.window)
        self._dt_ms=deque(maxlen=self.window)
        self._last_stamp_ns=None
        self._samples_since_update=0
        self.raw_offset_ms=0.0
        self.applied_offset_ms=0.0
        self.set_capture_backend(capture_backend)

    def set_capture_backend(self,backend):
        self.capture_backend=str(backend or '').lower()
        self.capture_bias_ms=float(CAPTURE_STALENESS_BIAS_MS.get(self.capture_backend,0.0))

    def clear_timestamp(self):
        self._last_stamp_ns=None

    def reset(self):
        self._ctrl_ms.clear()
        self._dt_ms.clear()
        self._last_stamp_ns=None
        self._samples_since_update=0
        self.raw_offset_ms=0.0
        self.applied_offset_ms=0.0

    def observe(self,stamp_ns,control_ms,*,allow_update=True):
        stamp_ns=int(stamp_ns)
        if math.isfinite(control_ms) and 0.0<=control_ms<=50.0:
            self._ctrl_ms.append(float(control_ms))
        if self._last_stamp_ns is not None:
            dt_ms=(stamp_ns-self._last_stamp_ns)/1e6
            if 5.0<=dt_ms<=100.0:
                self._dt_ms.append(float(dt_ms))
        self._last_stamp_ns=stamp_ns
        self._samples_since_update+=1
        if (self.enabled and allow_update
                and len(self._ctrl_ms)>=self.min_samples
                and len(self._dt_ms)>=self.min_samples
                and self._samples_since_update>=self.update_interval):
            med_ctrl=statistics.median(self._ctrl_ms)
            med_dt=statistics.median(self._dt_ms)
            raw=(med_ctrl-REF_CONTROL_MS)+0.5*(med_dt-REF_FRAME_DT_MS)+self.capture_bias_ms
            self.raw_offset_ms=raw
            target=0.0 if abs(raw)<AUTO_LATENCY_DEADBAND_MS else max(AUTO_LATENCY_MIN_MS,min(AUTO_LATENCY_MAX_MS,raw))
            updated=(1.0-self.alpha)*self.applied_offset_ms+self.alpha*target
            if target==0.0 and abs(updated)<0.05:
                updated=0.0
            self.applied_offset_ms=updated
            self._samples_since_update=0
        return self.applied_offset_ms

    def apply_to_config(self,config,base_leads):
        for key in ('floor_lead_ms','arc_lead_ms','lead_ms'):
            if key in base_leads:
                config[key]=base_leads[key]+self.applied_offset_ms
        return self.applied_offset_ms
