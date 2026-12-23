"""Offline audit of paired observations and predictive intervals."""
import math

def coverage(rows):
    total = valid = hits = 0
    width = 0.0
    for observed, lower, upper in rows:
        total += 1
        if any(v is None or not math.isfinite(v) for v in (observed,lower,upper)):
            continue
        if lower > upper:
            raise ValueError("reversed interval")
        valid += 1
        hits += lower <= observed <= upper
        width += upper-lower
    return {"total":total,"valid":valid,"missing":total-valid,
            "coverage":hits/valid if valid else None,
            "mean_width":width/valid if valid else None}

if __name__ == "__main__":
    result = coverage([(3,2,4),(5,0,4),(None,0,1)])
    assert result == {"total":3,"valid":2,"missing":1,"coverage":.5,"mean_width":3}
    print("Synthetic interval checks passed")
