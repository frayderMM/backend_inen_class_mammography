import requests
import os

def test_resource_access():
    base_url = "http://127.0.0.1:8000"
    # From previous script output:
    test_path = "/uploads/patients/patient_2/studies/study_2/analysis/izquierdo_cc_img.png"
    
    url = f"{base_url}{test_path}"
    print(f"Testing access to: {url}")
    
    try:
        response = requests.get(url)
        print(f"Status Code: {response.status_code}")
        if response.status_code == 200:
            print(f"Success! Content length: {len(response.content)} bytes")
            # Save it to check if it's a valid image
            with open("test_download.png", "wb") as f:
                f.write(response.content)
            print("Image saved to test_download.png")
        else:
            print(f"Failed! Response: {response.text}")
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    test_resource_access()
