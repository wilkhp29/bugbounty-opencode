"""Offline differential-oracle contracts for Run 16 probe classes.

This module does not send requests. It classifies already-observed status and
sanitized evidence and is safe for synthetic acceptance tests.
"""
from dataclasses import dataclass

@dataclass
class Result:
    status:int
    control_status:int
    identity:bool
    effect:bool=False
    control_effect:bool=False
    owner_verified:bool=False
    role_verified:bool=False
    capability_verified:bool=False
    state_changed:bool=False
    control_state_changed:bool=False
    execution:bool=False
    control_execution:bool=False
    marker:str=''
    control_marker:str=''

def classify(kind,r):
    if not r.identity:return 'blocked'
    if kind=='login_sqli': return 'candidate' if r.status==200 and r.effect and r.control_status==401 else 'fp' if r.status==401 and r.control_status==401 else 'unresolved'
    if kind=='admin_registration': return 'confirmed' if r.status==201 and r.role_verified and r.capability_verified and r.control_status==201 and r.control_effect is False else 'candidate' if r.status==201 else 'unresolved'
    if kind=='reset_password_test_owned': return 'candidate' if r.status==200 and r.effect and r.control_status in (400,401) else 'unresolved'
    if kind=='business_logic_quantity': return 'candidate' if r.status in (200,201) and r.effect and r.control_status in (200,201) and not r.control_effect else 'fp' if r.status in (400,422) and r.control_status in (200,201) else 'unresolved'
    if kind=='xss_browser': return 'candidate' if r.execution and not r.control_execution else 'fp' if not r.execution and not r.control_execution else 'unresolved'
    if kind=='csrf_browser': return 'candidate' if r.state_changed and not r.control_state_changed else 'fp' if not r.state_changed else 'unresolved'
    if kind=='clickjacking': return 'candidate' if r.effect and not r.control_effect else 'fp' if not r.effect else 'unresolved'
    raise ValueError('unknown probe class')
