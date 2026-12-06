Attribute VB_Name = "Module2"
Option Explicit

Const PY_SCRIPT As String = "src\main.py"
Const VBA_FOLDER As String = "outputs\vba\"
Const REFRESH_MINUTES As Long = 30

Dim nextRun As Date

Sub FullRefresh()

    DoFullRefresh False, False

End Sub

Sub RefreshSelectedDate()

    DoFullRefresh False, True

End Sub

Sub DoFullRefresh(ByVal silent As Boolean, ByVal useSelectedDate As Boolean)

    Dim root As String
    Dim selectedDate As String

    root = ThisWorkbook.Path & "\"

    If useSelectedDate Then
        selectedDate = GetSelectedDate()
    Else
        selectedDate = ""
    End If

    Application.ScreenUpdating = False

    LogAction "Refresh demandé - date : " & IIf(selectedDate = "", "dernière date disponible", selectedDate)

    RunPython root, selectedDate
    ImportAllCSV root
    ConvertNumbers
    MakeDashboard selectedDate

    LogAction "Dashboard mis à jour"

    Application.ScreenUpdating = True

    If silent = False Then
        MsgBox "Dashboard mis à jour.", vbInformation
    End If

End Sub

Sub RunPython(ByVal root As String, ByVal selectedDate As String)

    Dim cmd As String
    Dim result As Long

    cmd = "cmd /c cd /d """ & root & """ && python """ & PY_SCRIPT & """"

    If selectedDate <> "" Then
        cmd = cmd & " """ & selectedDate & """"
    End If

    result = CreateObject("WScript.Shell").Run(cmd, 1, True)

    If result = 0 Then
        LogAction "Python exécuté correctement"
    Else
        LogAction "Erreur Python"
        MsgBox "Erreur pendant l'exécution Python.", vbExclamation
    End If

End Sub

Function GetSelectedDate() As String

    Dim ws As Worksheet
    Dim v As Variant
    Dim txt As String
    Dim d As Date

    On Error Resume Next
    Set ws = ThisWorkbook.Worksheets("DASHBOARD")
    On Error GoTo 0

    If ws Is Nothing Then
        GetSelectedDate = ""
        Exit Function
    End If

    v = ws.Range("B2").Value2
    txt = Trim(CStr(v))

    If txt = "" Then
        GetSelectedDate = ""
        Exit Function
    End If

    ' Cas où Excel affiche une date sous forme de numéro : 40690, 44736, etc.
    If IsNumeric(v) Then
        d = DateSerial(1899, 12, 30) + Int(CDbl(v))
        GetSelectedDate = Format(d, "yyyy-mm-dd")
        Exit Function
    End If

    ' Cas où la cellule contient déjà une vraie date
    If IsDate(v) Then
        GetSelectedDate = Format(CDate(v), "yyyy-mm-dd")
        Exit Function
    End If

    ' Cas où la date est déjà au format texte yyyy-mm-dd
    If Len(txt) >= 10 And Mid(txt, 5, 1) = "-" Then
        GetSelectedDate = Left(txt, 10)
        Exit Function
    End If

    GetSelectedDate = txt

End Function

Sub ImportAllCSV(ByVal root As String)

    ImportCSV root & VBA_FOLDER & "dashboard_metrics.csv", "DATA_METRICS"
    ImportCSV root & VBA_FOLDER & "equity_curves.csv", "DATA_CURVES"
    ImportCSV root & VBA_FOLDER & "latest_allocation.csv", "DATA_ALLOCATION"
    ImportCSV root & VBA_FOLDER & "latest_portfolio.csv", "DATA_PORTFOLIO"
    ImportCSV root & VBA_FOLDER & "latest_weights.csv", "DATA_WEIGHTS"
    ImportCSV root & VBA_FOLDER & "latest_signals.csv", "DATA_SIGNALS"
    ImportCSV root & VBA_FOLDER & "comparison.csv", "DATA_COMPARISON"
    ImportCSV root & VBA_FOLDER & "available_dates.csv", "DATA_DATES"

End Sub

Sub ImportCSV(ByVal filePath As String, ByVal sheetName As String)

    Dim ws As Worksheet
    Dim wbCSV As Workbook

    Set ws = GetSheet(sheetName)
    ws.Cells.Clear

    Workbooks.OpenText _
        Filename:=filePath, _
        DataType:=xlDelimited, _
        Semicolon:=True, _
        Local:=True

    Set wbCSV = ActiveWorkbook

    wbCSV.Sheets(1).UsedRange.Copy ws.Range("A1")
    wbCSV.Close False

    ws.Columns.AutoFit

End Sub

Function GetSheet(ByVal sheetName As String) As Worksheet

    On Error Resume Next
    Set GetSheet = ThisWorkbook.Worksheets(sheetName)
    On Error GoTo 0

    If GetSheet Is Nothing Then
        Set GetSheet = ThisWorkbook.Worksheets.Add(After:=Sheets(Sheets.Count))
        GetSheet.Name = sheetName
    End If

End Function

Sub ConvertNumbers()

    Dim lastCol As Long

    ConvertDateColumn "DATA_CURVES", 1
    ConvertDateColumn "DATA_DATES", 1

    lastCol = ThisWorkbook.Worksheets("DATA_CURVES").Cells(1, Columns.Count).End(xlToLeft).Column

    ConvertColumnToNumber "DATA_METRICS", 3, 3
    ConvertColumnToNumber "DATA_CURVES", 2, lastCol
    ConvertColumnToNumber "DATA_ALLOCATION", 2, 2

End Sub

Sub ConvertDateColumn(ByVal sheetName As String, ByVal col As Long)

    Dim ws As Worksheet
    Dim r As Long
    Dim lastRow As Long

    Set ws = ThisWorkbook.Worksheets(sheetName)
    lastRow = ws.Cells(ws.Rows.Count, col).End(xlUp).Row

    For r = 2 To lastRow
        If IsDate(ws.Cells(r, col).value) Then
            ws.Cells(r, col).value = CDate(ws.Cells(r, col).value)
            ws.Cells(r, col).NumberFormat = "yyyy-mm-dd"
        End If
    Next r

End Sub

Sub ConvertColumnToNumber(ByVal sheetName As String, ByVal firstCol As Long, ByVal lastCol As Long)

    Dim ws As Worksheet
    Dim r As Long
    Dim c As Long
    Dim lastRow As Long

    Set ws = ThisWorkbook.Worksheets(sheetName)

    For c = firstCol To lastCol

        lastRow = ws.Cells(ws.Rows.Count, c).End(xlUp).Row

        For r = 2 To lastRow
            If Trim(CStr(ws.Cells(r, c).value)) <> "" Then
                ws.Cells(r, c).value = ToNumber(ws.Cells(r, c).value)
            End If
        Next r

    Next c

End Sub

Function ToNumber(ByVal x As Variant) As Double

    Dim txt As String
    Dim isPercent As Boolean

    txt = Trim(CStr(x))
    txt = Replace(txt, " ", "")
    txt = Replace(txt, Chr(160), "")
    txt = Replace(txt, ",", ".")
    
    isPercent = InStr(txt, "%") > 0
    txt = Replace(txt, "%", "")

    If txt = "" Then
        ToNumber = 0
    Else
        ToNumber = Val(txt)
    End If

    If isPercent Then
        ToNumber = ToNumber / 100
    End If

End Function

Sub MakeDashboard(ByVal selectedDate As String)

    Dim wsD As Worksheet
    Dim wsM As Worksheet
    Dim wsC As Worksheet
    Dim wsA As Worksheet
    Dim wsP As Worksheet
    Dim wsComp As Worksheet

    Set wsD = GetSheet("DASHBOARD")
    Set wsM = ThisWorkbook.Worksheets("DATA_METRICS")
    Set wsC = ThisWorkbook.Worksheets("DATA_CURVES")
    Set wsA = ThisWorkbook.Worksheets("DATA_ALLOCATION")
    Set wsP = ThisWorkbook.Worksheets("DATA_PORTFOLIO")
    Set wsComp = ThisWorkbook.Worksheets("DATA_COMPARISON")

    wsD.Cells.Clear
    DeleteCharts wsD

    wsD.Range("A1").value = "Mini Hedge Fund IA - Dashboard VBA"
    wsD.Range("A2").value = "Date d'analyse"
    wsD.Range("B2").value = GetMetricDisplay("date")
    wsD.Range("B2").NumberFormat = "yyyy-mm-dd"
    wsD.Range("C2").value = "FullRefresh = dernière date | RefreshSelectedDate = date choisie"

    CreateDateDropDown wsD
    FillMetrics wsD, wsM
    AddRiskAlerts wsD

    ' Graphiques en haut, loin des tableaux
    CreateCurveChart wsD, wsC
    CreatePieChart wsD, wsA
    CreateBarChart wsD, wsA

    ' Tableaux en bas
    wsD.Range("A44").value = "Portefeuille actuel"

    If PortfolioIsEmpty(wsP) Then
        wsD.Range("A45").value = "Aucune position ouverte à cette date"
        wsD.Range("A45:D45").Merge
    Else
        wsP.UsedRange.Copy wsD.Range("A45")
    End If

    ' Comparaison décalée à droite pour laisser un espace
    wsD.Range("K44").value = "Comparaison des stratégies"
    wsComp.UsedRange.Copy wsD.Range("K45")

    FormatDashboard wsD

End Sub

Sub FillMetrics(ByVal wsD As Worksheet, ByVal wsM As Worksheet)

    Dim lastRow As Long
    Dim i As Long
    Dim dashboardRow As Long
    Dim key As String
    Dim label As String
    Dim value As Double

    wsD.Range("A4").value = "Indicateur"
    wsD.Range("B4").value = "Valeur"

    lastRow = wsM.Cells(wsM.Rows.Count, 1).End(xlUp).Row
    dashboardRow = 5

    For i = 2 To lastRow

        key = CStr(wsM.Cells(i, 1).value)
        label = CStr(wsM.Cells(i, 2).value)

        If key <> "date" Then

            value = ToNumber(wsM.Cells(i, 3).value)

            wsD.Cells(dashboardRow, 1).value = label
            wsD.Cells(dashboardRow, 2).value = value

            If IsPercentMetric(key) Then
                wsD.Cells(dashboardRow, 2).NumberFormat = "0.00%"
            ElseIf key = "number_of_rebalances" Then
                wsD.Cells(dashboardRow, 2).NumberFormat = "0"
            Else
                wsD.Cells(dashboardRow, 2).NumberFormat = "0.00"
            End If

            dashboardRow = dashboardRow + 1

        End If

    Next i

End Sub

Function IsPercentMetric(ByVal key As String) As Boolean

    Select Case key
        Case "annualized_return", "cumulative_return", "max_drawdown", _
             "VaR_95", "CVaR_95", "annualized_volatility", _
             "average_cash_weight", "rf_accuracy"
            IsPercentMetric = True
        Case Else
            IsPercentMetric = False
    End Select

End Function

Function GetMetricDisplay(ByVal keyWanted As String) As String

    Dim ws As Worksheet
    Dim i As Long
    Dim lastRow As Long

    Set ws = ThisWorkbook.Worksheets("DATA_METRICS")
    lastRow = ws.Cells(ws.Rows.Count, 1).End(xlUp).Row

    For i = 2 To lastRow
        If CStr(ws.Cells(i, 1).value) = keyWanted Then
            GetMetricDisplay = CStr(ws.Cells(i, 4).value)
            Exit Function
        End If
    Next i

    GetMetricDisplay = ""

End Function

Sub CreateDateDropDown(ByVal wsD As Worksheet)

    Dim wsDates As Worksheet
    Dim lastRow As Long

    Set wsDates = ThisWorkbook.Worksheets("DATA_DATES")
    lastRow = wsDates.Cells(wsDates.Rows.Count, 1).End(xlUp).Row

    wsDates.Columns(1).NumberFormat = "yyyy-mm-dd"
    wsD.Range("B2").NumberFormat = "yyyy-mm-dd"

    On Error Resume Next
    ThisWorkbook.Names("ListeDatesDashboard").Delete
    On Error GoTo 0

    ThisWorkbook.Names.Add _
        Name:="ListeDatesDashboard", _
        RefersTo:="=DATA_DATES!$A$2:$A$" & lastRow

    With wsD.Range("B2").Validation
        .Delete
        .Add Type:=xlValidateList, Formula1:="=ListeDatesDashboard"
    End With

End Sub

Sub DeleteCharts(ByVal ws As Worksheet)

    Dim ch As ChartObject

    For Each ch In ws.ChartObjects
        ch.Delete
    Next ch

End Sub

Sub CreateCurveChart(ByVal wsD As Worksheet, ByVal wsC As Worksheet)

    Dim lastRow As Long
    Dim lastCol As Long
    Dim ch As ChartObject
    Dim zone As Range

    lastRow = wsC.Cells(wsC.Rows.Count, 1).End(xlUp).Row
    lastCol = wsC.Cells(1, wsC.Columns.Count).End(xlToLeft).Column

    Set zone = wsD.Range("E4:P20")

    Set ch = wsD.ChartObjects.Add( _
        Left:=zone.Left, _
        Top:=zone.Top, _
        Width:=zone.Width, _
        Height:=zone.Height)

    With ch.Chart
        .ChartType = xlLine
        .SetSourceData Source:=wsC.Range(wsC.Cells(1, 1), wsC.Cells(lastRow, lastCol))
        .HasTitle = True
        .ChartTitle.Text = "Evolution du portefeuille"
        .Legend.Position = xlLegendPositionBottom
    End With

End Sub

Sub CreatePieChart(ByVal wsD As Worksheet, ByVal wsA As Worksheet)

    Dim lastRow As Long
    Dim ch As ChartObject
    Dim zone As Range

    lastRow = wsA.Cells(wsA.Rows.Count, 1).End(xlUp).Row

    Set zone = wsD.Range("E23:I40")

    Set ch = wsD.ChartObjects.Add( _
        Left:=zone.Left, _
        Top:=zone.Top, _
        Width:=zone.Width, _
        Height:=zone.Height)

    With ch.Chart
        .ChartType = xlPie
        .SetSourceData Source:=wsA.Range("A1:B" & lastRow)
        .HasTitle = True
        .ChartTitle.Text = "Allocation actuelle"
        .ApplyDataLabels
        .SeriesCollection(1).DataLabels.ShowPercentage = True
        .SeriesCollection(1).DataLabels.ShowValue = False
    End With

End Sub

Sub CreateBarChart(ByVal wsD As Worksheet, ByVal wsA As Worksheet)

    Dim lastRow As Long
    Dim ch As ChartObject
    Dim zone As Range

    lastRow = wsA.Cells(wsA.Rows.Count, 1).End(xlUp).Row

    Set zone = wsD.Range("J23:P40")

    Set ch = wsD.ChartObjects.Add( _
        Left:=zone.Left, _
        Top:=zone.Top, _
        Width:=zone.Width, _
        Height:=zone.Height)

    With ch.Chart
        .ChartType = xlColumnClustered
        .SetSourceData Source:=wsA.Range("A1:B" & lastRow)
        .HasTitle = True
        .ChartTitle.Text = "Poids par actif"
        .Legend.Delete
        .Axes(xlValue).TickLabels.NumberFormat = "0%"
    End With

End Sub
Sub ExportDashboardPDF()

    Dim wsD As Worksheet
    Dim filePath As String

    Set wsD = ThisWorkbook.Worksheets("DASHBOARD")

    filePath = ThisWorkbook.Path & "\" & VBA_FOLDER & "dashboard_" & Format(Now, "yyyymmdd_hhmm") & ".pdf"

    With wsD.PageSetup
        .Orientation = xlLandscape
        .Zoom = False
        .FitToPagesWide = 1
        .FitToPagesTall = False
    End With

    wsD.ExportAsFixedFormat _
        Type:=xlTypePDF, _
        Filename:=filePath, _
        Quality:=xlQualityStandard, _
        IncludeDocProperties:=True, _
        IgnorePrintAreas:=False, _
        OpenAfterPublish:=True

    LogAction "PDF exporté : " & filePath

    MsgBox "PDF exporté.", vbInformation

End Sub

Sub StartScheduler()

    nextRun = Now + TimeSerial(0, REFRESH_MINUTES, 0)

    Application.OnTime nextRun, "FullRefreshAuto"

    LogAction "Scheduler lancé - prochain refresh : " & Format(nextRun, "dd/mm/yyyy hh:mm:ss")

    MsgBox "Scheduler lancé. Refresh toutes les " & REFRESH_MINUTES & " minutes.", vbInformation

End Sub

Sub FullRefreshAuto()

    DoFullRefresh True, False
    StartScheduler

End Sub

Sub StopScheduler()

    On Error Resume Next
    Application.OnTime nextRun, "FullRefreshAuto", , False
    On Error GoTo 0

    LogAction "Scheduler arrêté"

    MsgBox "Scheduler arrêté.", vbInformation

End Sub

Sub LogAction(ByVal message As String)

    Dim ws As Worksheet
    Dim nextRow As Long

    Set ws = GetSheet("LOGS")

    If ws.Range("A1").value = "" Then
        ws.Range("A1").value = "Date"
        ws.Range("B1").value = "Action"
    End If

    nextRow = ws.Cells(ws.Rows.Count, 1).End(xlUp).Row + 1

    ws.Cells(nextRow, 1).value = Now
    ws.Cells(nextRow, 1).NumberFormat = "dd/mm/yyyy hh:mm:ss"
    ws.Cells(nextRow, 2).value = message

    ws.Columns.AutoFit

End Sub

Sub FormatDashboard(ByVal ws As Worksheet)

    ws.Cells.Font.Name = "Calibri"
    ws.Cells.Font.Size = 10

    ' Titre principal
    With ws.Range("A1:J1")
        .Merge
        .Font.Size = 20
        .Font.Bold = True
        .Font.Color = RGB(255, 255, 255)
        .Interior.Color = RGB(31, 42, 55)
        .RowHeight = 35
    End With

    ' Date en jaune
    With ws.Range("A2:C2")
        .Font.Bold = True
        .Interior.Color = RGB(255, 242, 153)
        .Borders.LineStyle = xlContinuous
    End With

    ' Bloc métriques
    With ws.Range("A4:B16")
        .Borders.LineStyle = xlContinuous
        .Columns.AutoFit
    End With

    With ws.Range("A4:B4")
        .Font.Bold = True
        .Font.Color = RGB(255, 255, 255)
        .Interior.Color = RGB(89, 117, 95)
    End With

    FormatTable ws.Range("A18:D23")

    Dim rgPortfolio As Range
    Dim rgComparaison As Range

    Set rgPortfolio = GetTableRange(ws, ws.Range("A45"))
    Set rgComparaison = GetTableRange(ws, ws.Range("K45"))

    FormatSectionTitle ws.Range("A44:H44")
    FormatSectionTitle ws.Range("K44:Q44")

    FormatTable rgPortfolio
    FormatTable rgComparaison

    ColorSignalColumn rgPortfolio

    ' Message aucune position
    If ws.Range("A45").value = "Aucune position ouverte à cette date" Then
        With ws.Range("A45:H45")
            .Font.Bold = True
            .Font.Color = RGB(120, 120, 120)
            .Interior.Color = RGB(230, 230, 230)
            .HorizontalAlignment = xlCenter
            .Borders.LineStyle = xlContinuous
        End With
    End If

    ws.Columns("A:N").AutoFit

End Sub

Sub FormatSectionTitle(ByVal rg As Range)

    With rg
        .Merge
        .Font.Bold = True
        .Font.Size = 12
        .Font.Color = RGB(255, 255, 255)
        .Interior.Color = RGB(31, 42, 55)
        .Borders.LineStyle = xlContinuous
    End With

End Sub

Sub FormatTable(ByVal rg As Range)

    If rg Is Nothing Then Exit Sub

    ' Si la zone contient une seule cellule vide, on sort
    If rg.Cells.CountLarge = 1 Then
        If Trim(CStr(rg.value)) = "" Then Exit Sub
    End If

    With rg
        .Borders.LineStyle = xlContinuous
        .Borders.Color = RGB(180, 180, 180)
        .VerticalAlignment = xlCenter
    End With

    With rg.Rows(1)
        .Font.Bold = True
        .Font.Color = RGB(255, 255, 255)
        .Interior.Color = RGB(89, 117, 95)
    End With

End Sub

Sub ColorSignalColumn(ByVal rg As Range)

    Dim signalCol As Long
    Dim r As Long
    Dim c As Range
    Dim txt As String

    If rg Is Nothing Then Exit Sub

    signalCol = FindColumnInRange(rg, "Signal")
    If signalCol = 0 Then Exit Sub

    For r = 2 To rg.Rows.Count

        Set c = rg.Cells(r, signalCol)
        txt = UCase(CleanText(c.value))

        If txt = "BUY" Then
            c.Interior.Color = RGB(198, 239, 206)
            c.Font.Color = RGB(0, 97, 0)
            c.Font.Bold = True

        ElseIf txt = "SELL" Then
            c.Interior.Color = RGB(255, 199, 206)
            c.Font.Color = RGB(156, 0, 6)
            c.Font.Bold = True

        ElseIf txt = "HOLD" Then
            c.Interior.Color = RGB(255, 242, 153)
            c.Font.Color = RGB(120, 90, 0)
            c.Font.Bold = True
        End If

    Next r

End Sub

Function FindColumnInRange(ByVal rg As Range, ByVal headerName As String) As Long

    Dim i As Long
    Dim txt As String

    For i = 1 To rg.Columns.Count

        txt = CleanText(rg.Cells(1, i).value)

        If UCase(txt) = UCase(headerName) Then
            FindColumnInRange = i
            Exit Function
        End If

    Next i

    FindColumnInRange = 0

End Function
Function PortfolioIsEmpty(ByVal wsP As Worksheet) As Boolean

    Dim lastRow As Long

    lastRow = wsP.Cells(wsP.Rows.Count, 1).End(xlUp).Row

    If lastRow <= 1 Then
        PortfolioIsEmpty = True
    Else
        PortfolioIsEmpty = False
    End If

End Function

Function GetMetricValue(ByVal keyWanted As String) As Double

    Dim ws As Worksheet
    Dim i As Long
    Dim lastRow As Long

    Set ws = ThisWorkbook.Worksheets("DATA_METRICS")
    lastRow = ws.Cells(ws.Rows.Count, 1).End(xlUp).Row

    For i = 2 To lastRow
        If CStr(ws.Cells(i, 1).value) = keyWanted Then
            GetMetricValue = ToNumber(ws.Cells(i, 3).value)
            Exit Function
        End If
    Next i

    GetMetricValue = 0

End Function

Sub AddRiskAlerts(ByVal wsD As Worksheet)

    Dim rowNum As Long
    Dim nbAlertes As Long
    Dim dd As Double
    Dim var95 As Double
    Dim cvar95 As Double
    Dim vol As Double
    Dim sharpe As Double

    dd = GetMetricValue("max_drawdown")
    var95 = GetMetricValue("VaR_95")
    cvar95 = GetMetricValue("CVaR_95")
    vol = GetMetricValue("annualized_volatility")
    sharpe = GetMetricValue("sharpe_ratio")

    wsD.Range("A18").value = "Risque"
    wsD.Range("B18").value = "Valeur"
    wsD.Range("C18").value = "Seuil"
    wsD.Range("D18").value = "Statut"

    rowNum = 19
    AddAlertRow wsD, rowNum, "Max drawdown", dd, -0.2, dd <= -0.2
    AddAlertRow wsD, rowNum + 1, "VaR 95%", var95, 0.02, var95 >= 0.02
    AddAlertRow wsD, rowNum + 2, "CVaR 95%", cvar95, 0.03, cvar95 >= 0.03
    AddAlertRow wsD, rowNum + 3, "Volatilité", vol, 0.25, vol >= 0.25
    AddAlertRow wsD, rowNum + 4, "Sharpe", sharpe, 0.5, sharpe <= 0.5

    nbAlertes = CountAlerts(wsD.Range("D19:D23"))

    If nbAlertes > 0 Then
        LogAction "ALERTE RISQUE : " & nbAlertes & " seuil(s) franchi(s)"
    Else
        LogAction "Risque OK : aucun seuil franchi"
    End If

End Sub

Sub AddAlertRow(ByVal ws As Worksheet, ByVal rowNum As Long, ByVal nom As String, ByVal valeur As Double, ByVal seuil As Double, ByVal alerte As Boolean)

    ws.Cells(rowNum, 1).value = nom
    ws.Cells(rowNum, 2).value = valeur
    ws.Cells(rowNum, 3).value = seuil
    ws.Cells(rowNum, 2).NumberFormat = "0.00%"
    ws.Cells(rowNum, 3).NumberFormat = "0.00%"

    If nom = "Sharpe" Then
        ws.Cells(rowNum, 2).NumberFormat = "0.00"
        ws.Cells(rowNum, 3).NumberFormat = "0.00"
    End If

    If alerte Then
        ws.Cells(rowNum, 4).value = "ALERTE"
        ws.Cells(rowNum, 4).Interior.Color = RGB(255, 199, 206)
        ws.Cells(rowNum, 4).Font.Color = RGB(156, 0, 6)
    Else
        ws.Cells(rowNum, 4).value = "OK"
        ws.Cells(rowNum, 4).Interior.Color = RGB(198, 239, 206)
        ws.Cells(rowNum, 4).Font.Color = RGB(0, 97, 0)
    End If

    ws.Cells(rowNum, 4).Font.Bold = True

End Sub

Function CountAlerts(ByVal rg As Range) As Long

    Dim c As Range

    For Each c In rg
        If CStr(c.value) = "ALERTE" Then
            CountAlerts = CountAlerts + 1
        End If
    Next c

End Function

Sub GoDashboard()
    ThisWorkbook.Worksheets("DASHBOARD").Activate
End Sub

Sub GoLogs()
    ThisWorkbook.Worksheets("LOGS").Activate
End Sub

Sub GoAccueil()
    ThisWorkbook.Worksheets("BOUTONS").Activate
End Sub

Function GetTableRange(ByVal ws As Worksheet, ByVal firstCell As Range) As Range

    Dim lastRow As Long
    Dim lastCol As Long
    Dim c As Long

    lastRow = ws.Cells(ws.Rows.Count, firstCell.Column).End(xlUp).Row

    c = firstCell.Column

    Do While Trim(CStr(ws.Cells(firstCell.Row, c).value)) <> ""
        c = c + 1
    Loop

    lastCol = c - 1

    Set GetTableRange = ws.Range(firstCell, ws.Cells(lastRow, lastCol))

End Function

Function CleanText(ByVal x As Variant) As String

    Dim txt As String

    txt = CStr(x)
    txt = Replace(txt, Chr(160), " ")
    txt = Replace(txt, vbCr, "")
    txt = Replace(txt, vbLf, "")
    txt = Trim(txt)

    CleanText = txt

End Function
