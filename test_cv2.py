import cv2
import numpy as np
import os

def test_write():
    path = r"C:\CAD_INEN_DATA\test_write.png"
    img = np.zeros((100, 100, 3), dtype=np.uint8)
    img[:] = [0, 255, 0] # Green
    
    print(f"Attempting to write to: {path}")
    success = cv2.imwrite(path, img)
    print(f"Success: {success}")
    
    if success and os.path.exists(path):
        print("File verified on disk.")
        os.remove(path)
        print("Test file removed.")
    else:
        print("File NOT found on disk.")

if __name__ == "__main__":
    test_write()
