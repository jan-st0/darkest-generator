import numpy as np
import numpy.typing as npt

type FloatVector = np.ndarray[tuple[int], np.dtype[np.float64]]  # 1D float64 vector, shape (N,)
type FloatMatrix = np.ndarray[tuple[int, int], np.dtype[np.float64]]  # 2D float64 matrix, shape (N, F)
type FloatArray = npt.NDArray[np.float64]  # Any-dimension float64 array
