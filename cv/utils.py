import cv2

def get_contour_center(contour):
    M = cv2.moments(contour)
    if M["m00"] == 0:
        return 0, 0

    cX = int(M["m10"] / M["m00"])
    cY = int(M["m01"] / M["m00"])
    return cX, cY