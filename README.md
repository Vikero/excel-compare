# Excel Compare

Dependency-free Python comparison of stored cell values in visible XLSX/XLSM worksheets.

```powershell
python compare_excel.py original.xlsm modified.xlsm
```

Exit code 0 means equal; 1 means differences (or an unhandled error). Redirect stdout to save a report.

Matches worksheet names and cell addresses. Ignores formatting, macros and formulas themselves. Formula caches must be up to date; absent caches are treated as blank. Dates stored as numeric serials are compared as numbers, not formatted dates. Hidden rows and columns in visible sheets are included. Explicit empty inline strings may differ from absent cells. Source files are never modified.
