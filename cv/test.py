import cv2
import numpy as np
import scat
import players

if __name__ == "__main__":
    file_name = '../demos/2.mp4'

    # Creating a VideoCapture object to read the video
    cap = cv2.VideoCapture(file_name)

    if not cap.isOpened():
        print(f"Failed to open the video \"{file_name}\"!")
        exit(1)

    # Find Scat's position from the first frame
    ret, frame = cap.read()
    scat_position = scat.find_scat_position(frame)

    # Loop until the end of the video
    while cap.isOpened():

        # Capture frame-by-frame
        ret, frame = cap.read()
        ovarlays_frame = frame.copy()

        scat.mark_scat_position(ovarlays_frame, scat_position)

        players.test_card_detection(frame, ovarlays_frame)

        cv2.imshow('Game', ovarlays_frame)
        # define q as the exit button
        if cv2.waitKey(25) & 0xFF == ord('q'):
            break

    # release the video capture object
    cap.release()
    # Closes all the windows currently opened.
    cv2.destroyAllWindows()