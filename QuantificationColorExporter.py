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
            "Esteban Barreiro (Ágora 3D Academy)"
        ]
        self.parent.helpText = (
            "Extracts scalar quantification values (e.g., Absolute Closest Point distances, "
            "thickness maps) from the model selected in the module's dropdown selector, applies "
            "parent transforms into true RAS world coordinates, enforces consistent outward-facing "
            "normals, bakes the active Lookup Table (LUT) into 8-bit RGB vertex colors, and exports "
            "full-resolution .glb and .ply files."
        )
        self.parent.acknowledgementText = (
            "Created by Esteban Barreiro (Ágora 3D Academy) using Google Gemini."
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

        # Model selector dropdown (explicit selection required, defaults to None)
        self.modelSelector = slicer.qMRMLNodeComboBox()
        self.modelSelector.nodeTypes = ["vtkMRMLModelNode"]
        self.modelSelector.selectNodeUponCreation = False
        self.modelSelector.addEnabled = False
        self.modelSelector.removeEnabled = False
        self.modelSelector.noneEnabled = True
        self.modelSelector.showHidden = False
        self.modelSelector.showChildNodeTypes = False
        self.modelSelector.setMRMLScene(slicer.mrmlScene)
        self.modelSelector.setToolTip("Select the quantified 3D model node to export.")
        parametersFormLayout.addRow("Model to export:", self.modelSelector)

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

        # Optional manual normal flip for open surface meshes
        self.invertNormalsCheckBox = qt.QCheckBox("Invert normals (Flip face orientation)")
        self.invertNormalsCheckBox.toolTip = (
            "Reverses triangle winding order and normals. Useful for open surface meshes "
            "whose outward face appears inverted in external viewers."
        )
        self.invertNormalsCheckBox.checked = False
        parametersFormLayout.addRow(self.invertNormalsCheckBox)

        # Primary export action button
        self.exportButton = qt.QPushButton("Export Selected Model (RAS + Baked Colors)")
        self.exportButton.toolTip = (
            "Exports the model chosen in the selector above in RAS coordinates "
            "with consistent outward-facing normals and baked RGB vertex colors."
        )
        self.exportButton.setStyleSheet(
            "font-weight: bold; background-color: #2c3e50; color: white; padding: 8px;"
        )
        parametersFormLayout.addRow(self.exportButton)

        self.exportButton.connect("clicked(bool)", self.onExportButton)
        self.layout.addStretch(1)

    def onExportButton(self):
        logic = QuantificationColorExporterLogic()
        modelNode = self.modelSelector.currentNode()
        outputDir = self.outputDirectoryButton.directory
        formatChoice = self.formatComboBox.currentText
        invertNormals = self.invertNormalsCheckBox.checked

        try:
            exportedFiles = logic.exportModel(modelNode, outputDir, formatChoice, invertNormals)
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
    def _isNegativeDeterminantTransform(self, transformNode):
        """
        Returns True if the cumulative linear transform to world space has a
        negative determinant (reflection), which inverts triangle winding order.
        """
        if not transformNode:
            return False
        matrix = vtk.vtkMatrix4x4()
        transformNode.GetMatrixTransformToWorld(matrix)
        return matrix.Determinant() < 0.0

    def _orientNormalsOutward(self, polyData, reverseWinding=False):
        """
        Optionally reverses cell winding order for negative-determinant transforms
        or manual inversion, and runs vtkPolyDataNormals to enforce consistent
        normals without splitting vertices or disrupting point scalar indexing.
        """
        currentPolyData = polyData

        if reverseWinding:
            reverseSense = vtk.vtkReverseSense()
            reverseSense.SetInputData(currentPolyData)
            reverseSense.ReverseCellsOn()
            reverseSense.ReverseNormalsOn()
            reverseSense.Update()
            currentPolyData = reverseSense.GetOutput()

        normalsFilter = vtk.vtkPolyDataNormals()
        normalsFilter.SetInputData(currentPolyData)
        normalsFilter.ComputePointNormalsOn()
        normalsFilter.ComputeCellNormalsOn()
        normalsFilter.ConsistencyOn()
        normalsFilter.AutoOrientNormalsOn()
        normalsFilter.SplittingOff()
        normalsFilter.Update()
        return normalsFilter.GetOutput()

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

    def exportModel(self, modelNode, outputDir, formatChoice, invertNormals=False):
        """
        Applies parent MRML transforms into true RAS world coordinates, ensures
        consistent normals with optional manual flip, bakes active scalar LUT
        colors into RGB vertex attributes, and exports the specified model node.
        """
        if not modelNode or not modelNode.IsA("vtkMRMLModelNode"):
            raise RuntimeError(
                "No 3D model is selected in the 'Model to export' dropdown. "
                "Please select a valid model node before exporting."
            )

        rawPolyData = modelNode.GetPolyData()
        displayNode = modelNode.GetDisplayNode()

        if not rawPolyData or rawPolyData.GetNumberOfPoints() == 0:
            raise ValueError("The selected model contains no valid geometry.")

        # Apply parent MRML transforms into true RAS world coordinates
        rasPolyData = vtk.vtkPolyData()
        rasPolyData.DeepCopy(rawPolyData)

        hasNegativeTransform = False
        transformNode = modelNode.GetParentTransformNode()
        if transformNode:
            rasTransform = vtk.vtkGeneralTransform()
            transformNode.GetTransformToWorld(rasTransform)

            transformFilter = vtk.vtkTransformPolyDataFilter()
            transformFilter.SetInputData(rasPolyData)
            transformFilter.SetTransform(rasTransform)
            transformFilter.Update()
            rasPolyData = transformFilter.GetOutput()

            hasNegativeTransform = self._isNegativeDeterminantTransform(transformNode)

        # Enforce consistent normals and apply optional manual flip
        reverseWinding = hasNegativeTransform ^ invertNormals
        rasPolyData = self._orientNormalsOutward(rasPolyData, reverseWinding=reverseWinding)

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