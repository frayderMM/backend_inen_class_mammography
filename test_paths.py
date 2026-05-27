import os

def test_paths():
    patient_id = 1
    study_id = 1
    rel_base_dir = os.path.join("uploads", "patients", f"patient_{patient_id}", "studies", f"study_{study_id}", "temp")
    
    print(f"Base dir: {rel_base_dir}")
    
    results = []
    for side in ["izquierdo", "derecho"]:
        print(f"\nProcessing side: {side}")
        for v in ["mlo", "cc"]:
            img_rel = os.path.join(rel_base_dir, f"{side}_{v}_img.png").replace("\\", "/")
            mask_rel = os.path.join(rel_base_dir, f"{side}_{v}_mask.png").replace("\\", "/")
            print(f"  {v} image: {img_rel}")
            print(f"  {v} mask:  {mask_rel}")

if __name__ == "__main__":
    test_paths()
