====================================================================
AI STRUCTURAL CLEANER - PRO EDITION (SINGLE SCREEN)
====================================================================

Overview
--------
This software is an advanced, automated point cloud processing tool designed for Scan-to-BIM workflows. It utilizes a hybrid AI and Geometric pipeline to automatically isolate structural elements (slabs, columns) and prune dynamic noise (site personnel, equipment) from raw 3D site scans.

Key Features
------------
* Universal Upload: Supports .las, .ply, .pcd, and .xyz formats.
* AI Automation: Uses RANSAC and DBSCAN for autonomous noise and worker removal.
* Single-Screen UI: Built on PyQt5 with a deeply embedded PyVista VTK 3D engine.
* Native Editing: Seamless "Continuous Delete" lasso tool powered by VTK memory injection.
* Revit-Ready Export: Reconstructs original LAS headers and coordinate scales for accurate BIM placement.
* Time-Travel Memory: Full Undo/Redo stack protecting against accidental deletions.

Installation
------------
1. Ensure Python 3.8+ is installed.
2. Open your terminal in the project directory.
3. Run the following command to install all dependencies:
   pip install -r requirements.txt

How to Use
----------
1. Run `python main.py` to launch the dashboard.
2. Click "1. UPLOAD RAW .LAS" to load your scan.
3. (Optional) Adjust the Cleaning Parameters in the left sidebar based on site density.
4. Click "2. RUN AI CLEANING" to autonomously remove the floor and workers.
5. Click "🗑️ TOGGLE DELETE MODE" to turn on the interactive lasso. Click and drag boxes over any remaining noise to delete them. Click the button again or press 'D' to return to camera rotation.
6. Click "3. EXPORT CLEANED FILE" to save the final result for Revit or CloudCompare.

Keyboard Shortcuts
------------------
* 'D'               : Toggle Delete Mode (Lasso Tool) ON/OFF
* 'Ctrl + Z'        : Undo last deletion
* 'Ctrl + Y'        : Redo last deletion
* 'Ctrl + Shift + Z': Redo last deletion