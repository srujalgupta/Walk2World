import numpy as np
import pytest
from src.observation_bounds import equal_frame_bounds


def test_dense_partial_frame_cannot_dominate_full_view():
    full=np.column_stack([np.linspace(0,2,101)]*3)
    partial=np.column_stack([np.linspace(.8,1.2,101)]*3)
    expected=equal_frame_bounds({0:full,1:partial})
    actual=equal_frame_bounds({0:full,1:np.repeat(partial,30,axis=0)})
    assert np.allclose(actual,expected,atol=.021)
    assert actual[1,0]-actual[0,0]>1.5
    pooled=np.percentile(np.vstack([full,np.repeat(partial,30,axis=0)]),[5,95],axis=0)
    assert pooled[1,0]-pooled[0,0]<.5


@pytest.mark.parametrize('groups',[{}, {0:[]}, {0:[[float('nan'),0,0]]}, {0:[[1,2]]}])
def test_invalid_observations_rejected(groups):
    with pytest.raises(ValueError):equal_frame_bounds(groups)
