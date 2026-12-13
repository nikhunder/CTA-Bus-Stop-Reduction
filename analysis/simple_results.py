"""Export only computed scenarios without the three-scenario chart template."""
from pathlib import Path
import csv
from openpyxl import Workbook
from openpyxl.styles import Font
out=Path(__file__).parent/'outputs'
w=Workbook()
w.active.title='Run'
w.active.append(['Field calibration reference','Original (assumed)'])
for name in ('scenario_summary','travel_summary','passenger_impacts','service_reinvestment','operating_resources','walking_distribution','break_even','stop_impacts','field_summary'):
    sheet=w.create_sheet(name)
    with (out/(name+'.csv')).open() as f:
        rows=csv.reader(f)
        sheet.append(next(rows))
        for cell in sheet[1]:
            cell.font=Font(bold=True)
            sheet.column_dimensions[cell.column_letter].width=24
        sheet.freeze_panes='C2'
        def typed(x):
            try: return float(x)
            except ValueError: return x
        for row in rows: sheet.append(list(map(typed,row)))
        sheet.auto_filter.ref=sheet.dimensions
w.save(out/'CTA_Results.xlsx')
