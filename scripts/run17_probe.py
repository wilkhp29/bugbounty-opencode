"""Run 17 single-class contract: zero-star feedback on a fresh test-owned row."""
from bb_probes import Result

def classify_zero_star(*,identity_verified,zero_status,control_status,zero_rating,control_rating,zero_owner,control_owner):
    if not identity_verified:return 'blocked'
    if zero_status not in (200,201) or control_status not in (200,201):return 'unresolved'
    if not zero_owner or not control_owner:return 'unresolved'
    if zero_rating==0 and control_rating==1:return 'candidate'
    return 'fp'
