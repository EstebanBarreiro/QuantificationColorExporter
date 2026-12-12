# Quantification Color Exporter for 3D Slicer

An open-source scripted loadable module for **3D Slicer (v5.x+)** designed to export 3D surface models containing scalar quantification data (such as *Absolute Closest Point* distance maps, pre/post-surgical overlays, or cortical thickness analyses) while preserving active Lookup Table (LUT) color gradients through **vertex color baking** in true **RAS** anatomical coordinates.

---

## Purpose and Clinical Application

In oral and maxillofacial surgical planning and 3D morphometric analysis, tools such as *Model to Model Distance* generate color maps rendered dynamically via GPU Lookup Tables. Standard mesh exporters typically discard scalar color mappings or apply polygon decimation filters that degrade metric precision.

**Quantification Color Exporter** solves this workflow gap:
* **Strict Explicit Selection (No Automatic Fallback):** Strictly targets the `vtkMRMLModelNode` explicitly selected by the user in the **Subject Hierarchy** (`Data` module), preventing accidental exports of background or unintended scene nodes.
* **Full-Resolution Vertex Color Baking:** Maps the active scalar array and calibrated `Displayed Scalar Range` from the `Models` module into permanent 8-bit `RGB` vertex attributes (`vtkUnsignedCharArray`) without mesh decimation.
* **True RAS World Coordinates:** Explicitly applies any parent `vtkMRMLTransformNode` (`GetTransformToWorld`) via `vtkTransformPolyDataFilter` so exported meshes maintain exact anatomical alignment in **RAS** (*Right-Anterior-Superior*) space.
* **Web and Clinical Interoperability:** Exports binary `.ply` and web-ready `.glb` (glTF 2.0) files for interactive review in web browsers, mobile devices, Blender, or Sketchfab without requiring specialized medical imaging software.

---

## Workflow and Results

### 1. Active Quantification in 3D Slicer
![Quantification in 3D Slicer](docs/images/01-slicer-quantification.png)
*Scalar distance map and calibrated display range configured in 3D Slicer.*

### 2. Module Interface and Export
![Quantification Color Exporter UI](docs/images/02-module-ui.png)
*Explicit Subject Hierarchy model detection, output directory configuration, and RAS export.*

### 3. External Web / 3D Viewer Verification (.GLB)
![GLB Result with Baked Vertex Colors](docs/images/03-glb-viewer-result.png)
*Exported `.glb` mesh retaining full vertex resolution and exact color gradients.*

* **Interactive 3D Live Demo (Sketchfab):** [Inspect exported model on Sketchfab](https://skfb.ly/pNRYs)

---

## Installation in 3D Slicer

No compilation is required. Follow these steps to install the module locally in **3D Slicer (v5.x+)**:

1. **Download the Repository:**
   * Click **`<> Code`** > **`Download ZIP`** on this repository page (or clone via Git).
   * Extract the archive to a permanent local directory (e.g., `C:\SlicerModules\QuantificationColorExporter\`).
2. **Register the Module Path in 3D Slicer:**
   * Launch **3D Slicer**.
   * Open **`Edit`** > **`Application Settings`** (macOS: **`Slicer`** > **`Preferences`**).
   * Select **`Modules`** in the left sidebar.
   * Under **`Additional module paths`**, click **`Add`** and select the folder containing `QuantificationColorExporter.py`.
3. **Restart 3D Slicer:**
   * Click **`OK`** and restart 3D Slicer when prompted.
4. **Launch the Module:**
   * Open the **`Modules`** dropdown menu and navigate to **`Quantification Tools`** > **`Quantification Color Exporter`**.

> **Dependency Notice:** When exporting to **`.glb`** for the first time, the module will prompt you with an explicit confirmation dialog before installing the `trimesh` Python package into 3D Slicer's environment. Exporting to **`.ply`** uses native VTK libraries and requires no external packages.

---

## Quick Start Guide

1. Load or compute your quantified 3D model in 3D Slicer and configure the desired color scale and range under **`Models` > `Scalars` > `Displayed Range`**.
2. Open the **`Data`** module and **explicitly select** the target model node in the **Subject Hierarchy** tree.
3. Navigate to **`Quantification Tools` > `Quantification Color Exporter`**.
4. Select the **Output directory** and **Output format** (`GLB (.glb)`, `PLY (.ply)`, or `Both (.glb and .ply)`).
5. Click **`Export Selected Model (RAS + Baked Colors)`**.

---

## Authors and Credits

* **Esteban Barreiro** — [Ágora 3D Academy](https://agora3dstudio.com) *(Module architecture and development, created using Google Gemini)*.
* **Álvaro Germaín Zapata Mora** — *Clinical validation and oral & maxillofacial radiology use cases*.

---

## License

This project is licensed under the **MIT License** — see the [LICENSE](LICENSE) file for details.