import open3d as o3d
import os

# Change this to the actual name of your cleaned file!
file_path = "cleaned_scans/cleaned_2nd point cloud 00 (1).ply"

if os.path.exists(file_path):
    print(f"Opening {file_path}...")
    pcd = o3d.io.read_point_cloud(file_path)

    # This opens the interactive 3D window
    o3d.visualization.draw_geometries([pcd],
                                      window_name="Cleaned Point Cloud Viewer",
                                      width=1024, height=768)
else:
    print(f"❌ File not found: {file_path}")