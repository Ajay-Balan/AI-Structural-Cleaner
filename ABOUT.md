====================================================================
ABOUT THE ARCHITECTURE - M.TECH THESIS PROJECT
====================================================================

Project Context
---------------
Raw 3D point clouds captured from active construction sites contain heavy transient noise, particularly site personnel and temporary equipment. Manual cleaning of these multi-million point datasets is a severe bottleneck in Scan-to-BIM pipelines. This project automates the segmentation and cleaning process while providing a professional-grade graphical interface for surgical refinement.

The Algorithm Pipeline (The "Brain")
------------------------------------
The core automation relies on a two-stage decoupling and clustering algorithm:
1. Voxel Downsampling & SOR: Normalizes point density and removes statistical floating noise.
2. Geometric Decoupling (RANSAC): Mathematically isolates the primary ground plane (the slab). This critical step physically separates dynamic objects (workers) from the terrain, preventing them from structurally merging in the AI's view.
3. Volumetric AI Filtering (DBSCAN): Density-Based Spatial Clustering segments the remaining vertical objects. A population threshold autonomously preserves high-volume structural elements (columns) while pruning low-volume transient clusters (workers).

The Software Architecture (The "Body")
--------------------------------------
To move beyond a basic script, this tool was engineered as a Single-Screen Application mirroring commercial software architectures:
* UI Framework: PyQt5 for highly responsive, threaded UI management.
* Graphics Engine: PyVista (VTK) is directly embedded into the Qt layout. Normal estimation and lighting are applied to render points as illuminated spheres, matching CloudCompare's high-fidelity shading.
* Memory Management: A complex state-history stack tracks the boolean mask of millions of points, enabling instantaneous 'Undo' and 'Redo' functionality without reloading the dataset.
* Native C++ Event Injection: Bypasses standard UI keyboard event limitations by directly injecting VTK KeySym commands into the C++ interactor, allowing for a flawless, continuous "Rubber Band" deletion workflow.