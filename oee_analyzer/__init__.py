"""OEE & downtime analytics for PLC machine-state logs."""
from .models import CountEvent, Interval, State, StateEvent
from .oee import Analysis, OeeResult, analyze, build_intervals, compute_oee, downtime_pareto

__all__ = ["Analysis", "CountEvent", "Interval", "OeeResult", "State", "StateEvent",
           "analyze", "build_intervals", "compute_oee", "downtime_pareto"]
__version__ = "0.1.0"
