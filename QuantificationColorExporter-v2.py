import os
import tempfile
import vtk
import qt
import ctk
import slicer
from slicer.ScriptedLoadableModule import *

# =========================================================================
# 1. MODULE REGISTRATION
# =========================================================================
class QuantificationColorExporter(ScriptedLoadableModule):
    def __init__(self, parent):
        ScriptedLoadableModule.__init__(self, parent)
        self.parent.title = "Quantification Color Exporter"
        self.parent.categories = ["Quantification Tools"]
        self.parent.dependencies = []
        self.parent.contributors = [
            "Esteban Barreiro (Ágora 3D Academy)",
        ]
        self.parent.helpText = (
            "Extracts scalar quantification values (e.g., Absolute Closest Point distances, "
            "thickness maps) from the model explicitly selected in the interface, applies parent "
            "transforms into true RAS world coordinates, bakes the active Lookup Table (LUT) into "
            "8-bit RGB vertex colors, and exports full-resolution .glb and .ply files."
        )
        self.parent.acknowledgementText = (
            "Created by Esteban Barreiro (Ágora 3D Academy) using Google Gemini, "
            "with clinical validation by Álvaro Germaín Zapata Mora."
        )


# =========================================================================
# 2. USER INTERFACE (UI)
# =========================================================================
class QuantificationColorExporterWidget(ScriptedLoadableModuleWidget):
    def setup(self):
        ScriptedLoadableModuleWidget.setup(self)

        parametersCollapsibleButton = ctk.ctkCollapsibleButton()
        parametersCollapsibleButton.text = "Export Settings (RAS Space)"
        self.layout.addWidget(parametersCollapsibleButton)

        parametersFormLayout = qt.QFormLayout(parametersCollapsibleButton)

        # Output directory selector
        self.outputDirectoryButton = ctk.ctkDirectoryButton()
        self.outputDirectoryButton.directory = os.path.expanduser("~/Desktop")
        parametersFormLayout.addRow("Output directory:", self.outputDirectoryButton)

        # Output format selector
        self.formatComboBox = qt.QComboBox()
        self.formatComboBox.addItem("GLB (.glb)")
        self.formatComboBox.addItem("PLY (.ply)")
        self.formatComboBox.addItem("Both (.glb and .ply)")
        parametersFormLayout.addRow("Output format:", self.formatComboBox)

        # Primary export action button
        self.exportButton = qt.QPushButton("Export Selected Model (RAS + Baked Colors)")
        self.exportButton.toolTip = (
            "Exports the model explicitly selected in Subject Hierarchy in RAS coordinates "
            "with baked RGB vertex colors."
        )
        self.exportButton.setStyleSheet(
            "font-weight: bold; background-color: #2c3e50; color: white; padding: 8px;"
        )
        parametersFormLayout.addRow(self.exportButton)

        self.exportButton.connect("clicked(bool)", self.onExportButton)
        self.layout.addStretch(1)

    def onExportButton(self):
        logic = QuantificationColorExporterLogic()
        outputDir = self.outputDirectoryButton.directory
        formatChoice = self.formatComboBox.currentText

        try:
            exportedFiles = logic.exportSelectedModel(outputDir, formatChoice)
            filesList = "\n".join(exportedFiles)
            qt.QMessageBox.information(
                slicer.util.mainWindow(),
                "Export Successful",
                f"Model exported successfully in RAS space:\n{filesList}"
            )
        except Exception as e:
            slicer.util.errorDisplay(f"Export failed:\n{str(e)}")


# =========================================================================
# 3. PROCESSING LOGIC, RAS TRANSFORMATION & VERTEX COLOR BAKING
# =========================================================================
class QuantificationColorExporterLogic(ScriptedLoadableModuleLogic):
    def getSelectedModelNode(self):
        """
        Returns the vtkMRMLModelNode currently selected in Subject Hierarchy.
        Returns None if no valid model node is explicitly selected.
        """
        shNode = slicer.mrmlScene.GetSubjectHierarchyNode()
        if not shNode:
            return None

        try:
            shDataWidget = slicer.app.moduleManager().module("Data").widgetRepresentation()
            shTreeView = shDataWidget.findChild(slicer.qMRMLSubjectHierarchyTreeView)
            if shTreeView:
                selectedItemID = shTreeView.currentItem()
                if selectedItemID:
                    dataNode = shNode.GetItemDataNode(selectedItemID)
                    if dataNode and dataNode.IsA("vtkMRMLModelNode"):
                        return dataNode
        except Exception:
            pass

        return None

    def _writeBinaryPly(self, polyData, filePath):
        plyWriter = vtk.vtkPLYWriter()
        plyWriter.SetFileName(filePath)
        plyWriter.SetInputData(polyData)
        plyWriter.SetArrayName("RGB")
        plyWriter.SetColorModeToDefault()
        plyWriter.SetFileTypeToBinary()
        plyWriter.Write()

    def _ensureTrimesh(self):
        try:
            import trimesh
            return trimesh
        except ImportError:
            reply = qt.QMessageBox.question(
                slicer.util.mainWindow(),
                "Required Python Package",
                "Exporting to .GLB requires the 'trimesh' Python library.\n\n"
                "Do you authorize installing 'trimesh' inside 3D Slicer's Python environment?",
                qt.QMessageBox.Yes | qt.QMessageBox.No
            )
            if reply == qt.QMessageBox.Yes:
                slicer.util.pip_install("trimesh")
                import trimesh
                return trimesh
            raise RuntimeError(
                "GLB export cancelled: installation of the 'trimesh' package was not authorized."
            )

    def exportSelectedModel(self, outputDir, formatChoice):
        modelNode = self.getSelectedModelNode()
        if not modelNode:
            raise RuntimeError(
                "No 3D model is selected in the Subject Hierarchy (Data module). "
                "Please select a model node before exporting."
            )

        rawPolyData = modelNode.GetPolyData()
        displayNode = modelNode.GetDisplayNode()

        if not rawPolyData or rawPolyData.GetNumberOfPoints() == 0:
            raise ValueError("The selected model contains no valid geometry.")

        # Apply parent MRML transforms into true RAS world coordinates
        rasPolyData = vtk.vtkPolyData()
        rasPolyData.DeepCopy(rawPolyData)

        transformNode = modelNode.GetParentTransformNode()
        if transformNode:
            rasTransform = vtk.vtkGeneralTransform()
            transformNode.GetTransformToWorld(rasTransform)

            transformFilter = vtk.vtkTransformPolyDataFilter()
            transformFilter.SetInputData(rasPolyData)
            transformFilter.SetTransform(rasTransform)
            transformFilter.Update()
            rasPolyData = transformFilter.GetOutput()

        # Retrieve active scalar array and Lookup Table (LUT)
        scalars = rasPolyData.GetPointData().GetScalars()
        if not scalars and displayNode:
            activeScalarName = displayNode.GetActiveScalarName()
            if activeScalarName:
                scalars = rasPolyData.GetPointData().GetArray(activeScalarName)

        if not scalars:
            raise ValueError("The selected model does not contain scalar quantification data.")

        if not displayNode or not displayNode.GetColorNode():
            raise ValueError("The model display node does not have an assigned color table.")

        lut = displayNode.GetColorNode().GetLookupTable()
        scalarRange = (
            displayNode.GetDisplayedScalarRange()
            if hasattr(displayNode, "GetDisplayedScalarRange")
            else displayNode.GetScalarRange()
        )
        lut.SetRange(scalarRange[0], scalarRange[1])

        # Map scalars to 8-bit RGB vertex colors
        mappedColors = lut.MapScalars(scalars, vtk.VTK_COLOR_MODE_DEFAULT, -1)
        mappedColors.SetName("RGB")

        rasPolyData.GetPointData().SetScalars(mappedColors)
        rasPolyData.GetPointData().SetActiveScalars("RGB")
        rasPolyData.Modified()

        # Sanitize output filename
        cleanName = "".join(
            c for c in modelNode.GetName() if c.isalnum() or c in (" ", "_", "-")
        ).rstrip() or "exported_model"

        exportPly = "PLY" in formatChoice or "Both" in formatChoice
        exportGlb = "GLB" in formatChoice or "Both" in formatChoice
        exportedFiles = []

        if exportGlb:
            trimesh = self._ensureTrimesh()

        if exportPly:
            plyPath = os.path.join(outputDir, f"{cleanName}_RAS_baked.ply")
            self._writeBinaryPly(rasPolyData, plyPath)
            exportedFiles.append(plyPath)

            if exportGlb:
                glbPath = os.path.join(outputDir, f"{cleanName}_RAS_baked.glb")
                mesh = trimesh.load(plyPath)
                mesh.export(glbPath)
                exportedFiles.append(glbPath)
        elif exportGlb:
            glbPath = os.path.join(outputDir, f"{cleanName}_RAS_baked.glb")
            with tempfile.NamedTemporaryFile(suffix=".ply", delete=False) as tmpFile:
                tmpPlyPath = tmpFile.name
            try:
                self._writeBinaryPly(rasPolyData, tmpPlyPath)
                mesh = trimesh.load(tmpPlyPath)
                mesh.export(glbPath)
                exportedFiles.append(glbPath)
            finally:
                if os.path.exists(tmpPlyPath):
                    os.remove(tmpPlyPath)

        return exportedFiles
