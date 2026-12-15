from typing import Literal, TypedDict

FrameInterpolationEngine = Literal["None", "FILM", "RIFE v4.6"]
OpticalFlowMethod = Literal["None", "RAFT", "DIS Medium", "DIS Fine", "Farneback"]


class DeforumFrameInterpolation(TypedDict, total=False):
    frame_interpolation_engine: FrameInterpolationEngine
    frame_interpolation_x_amount: int
    frame_interpolation_slow_mo_enabled: bool
    frame_interpolation_slow_mo_amount: int


class DeforumOpticalFlow(TypedDict, total=False):
    diffusion_cadence: int
    optical_flow_cadence: OpticalFlowMethod
    cadence_flow_factor_schedule: str
    optical_flow_redo_generation: OpticalFlowMethod
    redo_flow_factor_schedule: str
