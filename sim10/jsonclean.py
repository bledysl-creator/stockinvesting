import numpy as np
def clean(o):
    if isinstance(o, dict): return {str(k): clean(x) for k, x in o.items()}
    if isinstance(o, (list, tuple)): return [clean(x) for x in o]
    if isinstance(o, (np.integer,)): return int(o)
    if isinstance(o, (float, np.floating)): return None if not np.isfinite(o) else round(float(o), 3)
    if isinstance(o, (np.bool_,)): return bool(o)
    return o
