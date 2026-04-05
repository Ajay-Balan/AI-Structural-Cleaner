import open3d as o3d
import numpy as np
from sklearn.cluster import DBSCAN
import laspy
import os
import glob


def automated_master_clean(input_path, output_path):
    print(f"🚀 Processing for Revit: {os.path.basename(input_path)}")

    try:
        # --- 1. LOAD ORIGINAL LAS ---
        original_las = laspy.read(input_path)
        points_data = np.vstack((original_las.x, original_las.y, original_las.z)).transpose()
        colors_data = np.vstack((original_las.red, original_las.green, original_las.blue)).transpose() / 65535.0

        pcd = o3d.geometry.PointCloud()
        pcd.points = o3d.utility.Vector3dVector(points_data)
        pcd.colors = o3d.utility.Vector3dVector(colors_data)

        # --- 2. THE CLEANING PIPELINE ---
        pcd = pcd.voxel_down_sample(voxel_size=0.03)
        pcd, ind = pcd.remove_statistical_outlier(nb_neighbors=25, std_ratio=0.5)  # Optimized ratio

        plane_model, inliers = pcd.segment_plane(distance_threshold=0.07, ransac_n=3, num_iterations=1000)
        floor_pcd = pcd.select_by_index(inliers)
        above_floor_pcd = pcd.select_by_index(inliers, invert=True)

        obj_points = np.asarray(above_floor_pcd.points)
        if len(obj_points) > 0:
            clustering = DBSCAN(eps=0.10, min_samples=10).fit(obj_points)  # Optimized eps
            labels = clustering.labels_
            (unique_labels, counts) = np.unique(labels, return_counts=True)

            keep_threshold = 1200  # Optimized for workers
            valid_labels = unique_labels[counts > keep_threshold]
            valid_labels = valid_labels[valid_labels != -1]
            mask = np.isin(labels, valid_labels)
            structural_objects = above_floor_pcd.select_by_index(np.where(mask)[0])
        else:
            structural_objects = o3d.geometry.PointCloud()

        final_pcd = floor_pcd + structural_objects

        # --- 3. SAVE AS .LAS (The Revit Export Logic) ---
        # Create a new LAS file with the same header as original (keeps coordinate system)
        new_header = laspy.LasHeader(point_format=original_las.header.point_format,
                                     version=original_las.header.version)
        new_header.offsets = original_las.header.offsets
        new_header.scales = original_las.header.scales

        cleaned_las = laspy.LasData(new_header)

        # Extract points and scale back to LAS format
        final_points = np.asarray(final_pcd.points)
        cleaned_las.x = final_points[:, 0]
        cleaned_las.y = final_points[:, 1]
        cleaned_las.z = final_points[:, 2]

        # Extract colors and scale back to 16-bit (0-65535)
        final_colors = (np.asarray(final_pcd.colors) * 65535).astype(np.uint16)
        cleaned_las.red = final_colors[:, 0]
        cleaned_las.green = final_colors[:, 1]
        cleaned_las.blue = final_colors[:, 2]

        cleaned_las.write(output_path)
        print(f"✅ Revit-Ready LAS saved to: {output_path}\n")

    except Exception as e:
        print(f"❌ Error: {e}")


# Update the main() file extension back to .las
def main():
    input_dir = "raw_scans"
    output_dir = "cleaned_scans"
    if not os.path.exists(output_dir): os.makedirs(output_dir)

    files = glob.glob(os.path.join(input_dir, "*.las"))
    for f in files:
        # Notice we are now saving with .las extension!
        save_path = os.path.join(output_dir, f"CLEANED_REVIT_{os.path.basename(f)}")
        automated_master_clean(f, save_path)

    print("🎉 ALL FILES PROCESSED SUCCESSFULLY.")


if __name__ == "__main__":
    main()