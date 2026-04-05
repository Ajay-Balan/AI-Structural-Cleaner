import sys
import os
import numpy as np
import open3d as o3d
import laspy
from sklearn.cluster import DBSCAN

os.environ["QT_API"] = "pyqt5"
os.environ["QT_MAC_WANTS_LAYER"] = "1"

from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout,
                             QHBoxLayout, QPushButton, QLabel, QSlider, QFileDialog,
                             QMessageBox, QTextEdit, QFrame)
from PyQt5.QtCore import Qt, QTimer, QEvent

import pyvista as pv
from pyvistaqt import QtInteractor
import warnings

warnings.filterwarnings("ignore")

class PointCloudApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("AI Structural Cleaner - Pro Edition (Single Screen)")
        self.resize(1400, 900)

        # --- APPLY CLOUDCOMPARE DARK THEME ---
        self.setStyleSheet("""
            QMainWindow, QWidget { background-color: #2b2b2b; color: #ffffff; font-family: Roboto, Arial; }
            QPushButton { background-color: #3B8ED0; border: none; padding: 10px; border-radius: 5px; font-weight: bold; }
            QPushButton:hover { background-color: #1F6AA5; }
            QPushButton:disabled { background-color: #555555; color: #888888; }
            QTextEdit { background-color: #1e1e1e; border: 1px solid #555; color: #00FF00; font-family: Consolas; }
            QLabel { font-size: 12px; }
            QSlider::groove:horizontal { border: 1px solid #999999; height: 8px; background: #555555; border-radius: 4px; }
            QSlider::handle:horizontal { background: #3B8ED0; border: 1px solid #3B8ED0; width: 14px; margin: -4px 0; border-radius: 7px; }
        """)

        # --- DATA MEMORY & STATE ---
        self.current_pts = None
        self.current_colors = None
        self.valid_mask = None
        self.history = []
        self.history_index = -1
        self.delete_mode = False

        self.defaults = {
            "voxel": 0.03, "sor_n": 25, "sor_r": 0.5,
            "ransac": 0.07, "eps": 0.10, "min_pts": 1200
        }

        # --- MAIN LAYOUT SETUP ---
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QHBoxLayout(central_widget)

        # ==========================================
        # LEFT PANEL (SIDEBAR)
        # ==========================================
        sidebar = QFrame()
        sidebar.setFixedWidth(350)
        sidebar_layout = QVBoxLayout(sidebar)

        title = QLabel("CLEANING PARAMETERS")
        title.setStyleSheet("font-size: 16px; font-weight: bold; margin-bottom: 10px;")
        sidebar_layout.addWidget(title)

        self.sliders = {}
        self.slider_labels = {}

        self.add_slider(sidebar_layout, "Voxel Size (m):", "voxel", 0.01, 0.15, 1000)
        self.add_slider(sidebar_layout, "SOR Neighbors:", "sor_n", 5, 100, 1)
        self.add_slider(sidebar_layout, "SOR Std Ratio:", "sor_r", 0.1, 2.0, 100)
        self.add_slider(sidebar_layout, "Floor Thickness (m):", "ransac", 0.01, 0.3, 1000)
        self.add_slider(sidebar_layout, "AI Search Radius (eps):", "eps", 0.05, 0.5, 100)
        self.add_slider(sidebar_layout, "Min Cluster Points:", "min_pts", 100, 3000, 1)

        btn_reset = QPushButton("RESET TO DEFAULTS")
        btn_reset.setStyleSheet("background-color: #A94442;")
        btn_reset.clicked.connect(self.reset_defaults)
        sidebar_layout.addWidget(btn_reset)
        sidebar_layout.addStretch()

        main_layout.addWidget(sidebar)

        # ==========================================
        # RIGHT PANEL (VIEWER & BUTTONS)
        # ==========================================
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)

        top_buttons = QHBoxLayout()
        self.btn_upload = QPushButton("1. UPLOAD RAW FILE")
        self.btn_upload.clicked.connect(self.upload_file)
        top_buttons.addWidget(self.btn_upload)

        self.btn_clean = QPushButton("2. RUN AI CLEANING")
        self.btn_clean.setStyleSheet("background-color: #28a745;")
        self.btn_clean.clicked.connect(self.process_cloud)
        top_buttons.addWidget(self.btn_clean)

        self.btn_save = QPushButton("3. EXPORT CLEANED FILE")
        self.btn_save.setEnabled(False)
        self.btn_save.clicked.connect(self.save_file)
        top_buttons.addWidget(self.btn_save)

        # THE DEDICATED DELETE BUTTON
        self.btn_delete_toggle = QPushButton("DELETE MODE [OFF]")
        self.btn_delete_toggle.setStyleSheet("background-color: #555;")
        self.btn_delete_toggle.clicked.connect(self.toggle_delete_mode)
        top_buttons.addWidget(self.btn_delete_toggle)

        btn_undo = QPushButton("⟲ UNDO")
        btn_undo.setStyleSheet("background-color: #555;")
        btn_undo.clicked.connect(self.undo)
        top_buttons.addWidget(btn_undo)

        btn_redo = QPushButton("⟳ REDO")
        btn_redo.setStyleSheet("background-color: #555;")
        btn_redo.clicked.connect(self.redo)
        top_buttons.addWidget(btn_redo)

        right_layout.addLayout(top_buttons)

        # --- EMBEDDED 3D VIEWER ---
        self.plotter = QtInteractor(right_panel)
        self.plotter.set_background(color=[0.15, 0.15, 0.2])
        right_layout.addWidget(self.plotter.interactor, stretch=1)

        # --- LOG CONSOLE ---
        self.status_log = QTextEdit()
        self.status_log.setReadOnly(True)
        self.status_log.setFixedHeight(100)
        right_layout.addWidget(self.status_log)

        main_layout.addWidget(right_panel)
        self.log("System Ready. Upload a file to begin.")

        # ==========================================
        # BULLETPROOF KEYBOARD LISTENER
        # ==========================================
        QApplication.instance().installEventFilter(self)

    def eventFilter(self, obj, event):
        """Catches global hotkeys flawlessly."""
        if event.type() == QEvent.KeyPress:
            if event.key() == Qt.Key_Z and event.modifiers() == Qt.ControlModifier:
                self.undo()
                return True
            elif event.key() == Qt.Key_Z and event.modifiers() == (Qt.ControlModifier | Qt.ShiftModifier):
                self.redo()
                return True
            elif event.key() == Qt.Key_Y and event.modifiers() == Qt.ControlModifier:
                self.redo()
                return True
        return super().eventFilter(obj, event)

    def closeEvent(self, event):
        """Safe shutdown."""
        if hasattr(self, 'plotter'):
            self.plotter.close()
        event.accept()

    # --- CONTINUOUS DELETE MODE LOGIC ---
    def toggle_delete_mode(self):
        if self.current_pts is None: return

        self.delete_mode = not self.delete_mode

        if self.delete_mode:
            self.btn_delete_toggle.setText("DELETE MODE [ON]")
            self.btn_delete_toggle.setStyleSheet("background-color: #C82333;")
            self.log("✂️ Delete Mode ON. Left-click and drag to delete. Click button again to turn off.")
            self.render_scene()
        else:
            self.btn_delete_toggle.setText("DELETE MODE [OFF]")
            self.btn_delete_toggle.setStyleSheet("background-color: #555;")
            self.plotter.disable_picking()
            self.plotter.enable_trackball_style()
            self.log("Delete mode OFF. Camera rotation restored.")

    def force_rubber_band(self):
        if self.delete_mode and hasattr(self.plotter, 'iren'):
            vtk_iren = self.plotter.iren.interactor # Get underlying C++ VTK object
            if vtk_iren:
                vtk_iren.SetKeyEventInformation(0, 0, 'r', 1, 'r')
                vtk_iren.InvokeEvent('KeyPressEvent')
                vtk_iren.InvokeEvent('CharEvent')

    # --- 3D RENDERING ---
    def render_scene(self):
        self.plotter.clear()

        visible_pts = self.current_pts[self.valid_mask]
        visible_colors = self.current_colors[self.valid_mask]

        if len(visible_pts) == 0: return

        cloud = pv.PolyData(visible_pts)
        cloud['RGB'] = visible_colors
        cloud['Global_ID'] = np.arange(len(self.current_pts))[self.valid_mask]

        self.plotter.add_mesh(cloud, scalars='RGB', rgb=True, point_size=4.0, render_points_as_spheres=True)
        self.plotter.disable_picking()

        if self.delete_mode:
            self.plotter.enable_cell_picking(mesh=cloud, callback=self.pick_callback, show=False, show_message=False)
            # Give the C++ engine 100ms to load, then natively trigger 'R'
            QTimer.singleShot(100, self.force_rubber_band)

    def pick_callback(self, selected_mesh):
        try:
            if selected_mesh.n_points > 0:
                selected_global_ids = selected_mesh['Global_ID']
                self.valid_mask[selected_global_ids] = False
                self.save_state(f"✂️ Deleted {len(selected_global_ids)} points manually.")
                # Draw the scene again (which triggers force_rubber_band automatically)
                QTimer.singleShot(0, self.render_scene)
        except Exception as e:
            self.log(f"⚠️ Selection error: {e}")

    # --- UI HELPERS ---
    def add_slider(self, layout, label_text, key, min_val, max_val, scale):
        row = QHBoxLayout()
        name_label = QLabel(label_text)
        val_label = QLabel()
        val_label.setStyleSheet("color: #3B8ED0; font-weight: bold;")
        row.addWidget(name_label)
        row.addStretch()
        row.addWidget(val_label)
        layout.addLayout(row)

        slider = QSlider(Qt.Horizontal)
        slider.setMinimum(int(min_val * scale))
        slider.setMaximum(int(max_val * scale))
        slider.setValue(int(self.defaults[key] * scale))

        slider.valueChanged.connect(lambda val, k=key, s=scale, lbl=val_label: self.update_slider(k, val / s, lbl))
        layout.addWidget(slider)

        self.sliders[key] = (slider, scale)
        self.slider_labels[key] = val_label
        self.update_slider(key, self.defaults[key], val_label)

    def update_slider(self, key, value, label):
        if key in ["sor_n", "min_pts"]:
            label.setText(str(int(value)))
        else:
            label.setText(f"{value:.3f}")

    def reset_defaults(self):
        for key, default_val in self.defaults.items():
            slider, scale = self.sliders[key]
            slider.setValue(int(default_val * scale))
        self.log("Parameters reset.")

    def log(self, message):
        self.status_log.append(f"> {message}")
        self.status_log.ensureCursorVisible()

    # --- STATE MEMORY LOGIC ---
    def save_state(self, message="State saved."):
        self.history = self.history[:self.history_index + 1]
        self.history.append(self.valid_mask.copy())
        self.history_index += 1
        self.log(message)

    def undo(self):
        if self.history_index > 0:
            self.history_index -= 1
            self.valid_mask = self.history[self.history_index].copy()
            self.render_scene()
            self.log("⟲ Undo successful.")
        else:
            self.log("⚠️ Nothing to undo.")

    def redo(self):
        if self.history_index < len(self.history) - 1:
            self.history_index += 1
            self.valid_mask = self.history[self.history_index].copy()
            self.render_scene()
            self.log("⟳ Redo successful.")
        else:
            self.log("⚠️ Nothing to redo.")

    # --- WORKFLOW FUNCTIONS ---
    def upload_file(self):
        file_filter = "All Supported Files (*.las *.ply *.pcd *.xyz);;LAS files (*.las);;PLY files (*.ply);;PCD files (*.pcd)"
        path, _ = QFileDialog.getOpenFileName(self, "Open Point Cloud", "", file_filter)

        if path:
            self.input_path = path
            self.log(f"Loading raw file: {os.path.basename(self.input_path)}...")
            QApplication.processEvents()

            ext = os.path.splitext(self.input_path)[1].lower()

            try:
                # 2. Logic for .LAS files (Using laspy for 16-bit color preservation)
                if ext == '.las':
                    las = laspy.read(self.input_path)
                    self.current_pts = np.vstack((las.x, las.y, las.z)).transpose()
                    self.current_colors = np.vstack((las.red, las.green, las.blue)).transpose() / 65535.0

                # 3. Logic for ALL OTHER files (Using Open3D)
                else:
                    temp_pcd = o3d.io.read_point_cloud(self.input_path)
                    self.current_pts = np.asarray(temp_pcd.points)

                    # Check if the file actually has colors, if not, make it grey so it doesn't crash
                    if len(temp_pcd.colors) > 0:
                        self.current_colors = np.asarray(temp_pcd.colors)
                    else:
                        self.current_colors = np.ones_like(self.current_pts) * 0.5

                        # Reset UI and Memory States
                self.valid_mask = np.ones(len(self.current_pts), dtype=bool)
                self.history = []
                self.history_index = -1
                self.delete_mode = False
                self.btn_delete_toggle.setText("DELETE MODE [OFF]")
                self.btn_delete_toggle.setStyleSheet("background-color: #555;")

                self.save_state("Loaded RAW file into Memory.")
                self.render_scene()
                self.plotter.reset_camera()

            except Exception as e:
                self.log(f"❌ Failed to load file: {e}")

    def process_cloud(self):
        if not self.input_path:
            QMessageBox.critical(self, "Error", "Please upload a file first!")
            return

        try:
            self.log("🚀 Running AI Processing...")
            QApplication.processEvents()

            pcd = o3d.geometry.PointCloud()
            pcd.points = o3d.utility.Vector3dVector(self.current_pts)
            pcd.colors = o3d.utility.Vector3dVector(self.current_colors)

            v_size = self.sliders["voxel"][0].value() / self.sliders["voxel"][1]
            s_n = int(self.sliders["sor_n"][0].value() / self.sliders["sor_n"][1])
            s_r = self.sliders["sor_r"][0].value() / self.sliders["sor_r"][1]
            r_d = self.sliders["ransac"][0].value() / self.sliders["ransac"][1]
            e_p = self.sliders["eps"][0].value() / self.sliders["eps"][1]
            m_p = int(self.sliders["min_pts"][0].value() / self.sliders["min_pts"][1])

            pcd = pcd.voxel_down_sample(voxel_size=v_size)
            pcd, _ = pcd.remove_statistical_outlier(nb_neighbors=s_n, std_ratio=s_r)

            _, inliers = pcd.segment_plane(distance_threshold=r_d, ransac_n=3, num_iterations=1000)
            floor = pcd.select_by_index(inliers)
            others = pcd.select_by_index(inliers, invert=True)

            obj_pts = np.asarray(others.points)
            if len(obj_pts) > 0:
                clustering = DBSCAN(eps=e_p, min_samples=10).fit(obj_pts)
                labels = clustering.labels_
                u_labels, counts = np.unique(labels, return_counts=True)
                keep_mask = np.isin(labels, u_labels[(counts > m_p) & (u_labels != -1)])
                structures = others.select_by_index(np.where(keep_mask)[0])
            else:
                structures = o3d.geometry.PointCloud()

            final_pcd = floor + structures

            self.current_pts = np.asarray(final_pcd.points)
            self.current_colors = np.asarray(final_pcd.colors)
            self.valid_mask = np.ones(len(self.current_pts), dtype=bool)

            self.history = []
            self.history_index = -1

            if self.delete_mode:
                self.toggle_delete_mode()

            self.save_state("✅ AI Cleaning Complete!")
            self.render_scene()
            self.plotter.reset_camera()
            self.btn_save.setEnabled(True)

        except Exception as e:
            self.log(f"❌ Error: {str(e)}")

    def save_file(self):
        path, _ = QFileDialog.getSaveFileName(self, "Export Cleaned File", "",
                                              "LAS file (*.las);;PLY file (*.ply);;PCD file (*.pcd)")
        if not path: return

        try:
            self.log(f"Exporting to {os.path.basename(path)}...")
            QApplication.processEvents()

            final_pts = self.current_pts[self.valid_mask]
            final_colors = self.current_colors[self.valid_mask]

            ext = os.path.splitext(path)[1].lower()

            if ext == ".las":
                input_ext = os.path.splitext(self.input_path)[1].lower()

                # If the original file was a LAS, copy its exact Revit/BIM coordinates
                if input_ext == '.las':
                    original_las = laspy.read(self.input_path)
                    new_header = laspy.LasHeader(point_format=original_las.header.point_format,
                                                 version=original_las.header.version)
                    new_header.offsets = original_las.header.offsets
                    new_header.scales = original_las.header.scales
                else:
                    # If original was PLY/PCD, create a standard generic LAS header
                    new_header = laspy.LasHeader(point_format=3, version="1.2")

                cleaned_las = laspy.LasData(new_header)
                cleaned_las.x, cleaned_las.y, cleaned_las.z = final_pts[:, 0], final_pts[:, 1], final_pts[:, 2]

                scaled_colors = (final_colors * 65535).astype(np.uint16)
                cleaned_las.red, cleaned_las.green, cleaned_las.blue = scaled_colors[:, 0], scaled_colors[:, 1], \
                scaled_colors[:, 2]

                cleaned_las.write(path)
            else:
                # Open3D handles standard PLY and PCD saving automatically
                pcd = o3d.geometry.PointCloud()
                pcd.points = o3d.utility.Vector3dVector(final_pts)
                pcd.colors = o3d.utility.Vector3dVector(final_colors)
                o3d.io.write_point_cloud(path, pcd)

            self.log(f"💾 File exported successfully: {os.path.basename(path)}")
            QMessageBox.information(self, "Success", "File exported successfully!")

        except Exception as e:
            self.log(f"❌ Export Error: {e}")
            QMessageBox.critical(self, "Error", f"Failed to save file:\n{e}")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = PointCloudApp()
    window.show()
    sys.exit(app.exec_())