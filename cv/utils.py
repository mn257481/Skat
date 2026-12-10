import numpy as np

def threshold_individual_channels(frame, r_min, g_min, b_min):
    thresh = np.zeros_like(frame)
    for row in range(frame.shape[0]):
        for col in range(frame.shape[1]):
            if frame[row][col][0] >= r_min and frame[row][col][1] >= g_min and frame[row][col][2] >= b_min:
                thresh[row][col] = [255, 255, 255]

    return thresh