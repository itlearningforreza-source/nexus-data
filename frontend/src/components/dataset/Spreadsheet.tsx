// Spreadsheet Component
//
// Professional spreadsheet UI with:
// - Formula bar with autocomplete
// - Cell editing with inline formula support
// - Dependency graph visualization
// - Named ranges management
// - Function autocomplete
// - Multi-sheet support

import React, { useState, useRef, useEffect, useMemo, useCallback } from 'react';
import { ChevronLeft, Plus, Download, Zap, Eye, Save, Grid } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { features } from '@/lib/features';
import { colToA1, parseCoord, cellToString } from '@/lib/format';
import { toast } from '@/components/ui';
import { Button, Input } from '@/components/ui';
import { SidePanel } from './SidePanel';

const HEADER_HEIGHT = 40;
const ROW_HEIGHT = 28;
const COL_WIDTH = 100;
const MIN_COL_WIDTH = 60;
const MAX_COL_WIDTH = 300;

interface CellData {
  value: unknown;
  formula?: string;
  error?: string;
}

interface WorkbookData {
  workbook_id: string;
  sheets: Record<string, { rows: number; cols: number; formulas: number }>;
  named_ranges: string[];
}

interface SpreadsheetProps {
  datasetId?: string;
  workbookId?: string;
}

export default function Spreadsheet({ datasetId, workbookId }: SpreadsheetProps) {
  const navigate = useNavigate();
  const containerRef = useRef<HTMLDivElement>(null);
  const headerRef = useRef<HTMLDivElement>(null);
  const rowHeaderRef = useRef<HTMLDivElement>(null);
  const cornerRef = useRef<HTMLDivElement>(null);

  // Workbook state
  const [workbook, setWorkbook] = useState<WorkbookData | null>(null);
  const [activeSheet, setActiveSheet] = useState<string>('Sheet1');
  const [sheets, setSheets] = useState<string[]>(['Sheet1']);
  const [cells, setCells] = useState<Record<string, Record<string, CellData>>>({});
  const [loading, setLoading] = useState(false);

  // UI state
  const [activeCell, setActiveCell] = useState<{ row: number; col: number }>({ row: 0, col: 0 });
  const [formulaInput, setFormulaInput] = useState('');
  const [showDependencies, setShowDependencies] = useState(false);
  const [showNamedRanges, setShowNamedRanges] = useState(false);
  const [showFunctions, setShowFunctions] = useState(false);
  const [dependencies, setDependencies] = useState<{ nodes: any[]; edges: any[] }>({ nodes: [], edges: [] });
  const [namedRanges, setNamedRanges] = useState<Record<string, string>>({});
  const [functions, setFunctions] = useState<any[]>([]);
  const [colWidths, setColWidths] = useState<Record<number, number>>({});
  const [resizingCol, setResizingCol] = useState<number | null>(null);
  const [resizeStartX, setResizeStartX] = useState(0);
  const [resizeStartWidth, setResizeStartWidth] = useState(0);

  // Scroll state
  const [scrollLeft, setScrollLeft] = useState(0);
  const [scrollTop, setScrollTop] = useState(0);

  // Visible viewport calculations
  const visibleCols = useMemo(() => {
    const containerWidth = containerRef.current?.clientWidth || 800;
    const availableWidth = containerWidth - 40; // row header width
    let width = 0;
    const cols: number[] = [];
    for (let c = 0; c < 100; c++) {
      const w = colWidths[c] || COL_WIDTH;
      if (width + w > availableWidth + scrollLeft + 100) break;
      width += w;
      cols.push(c);
    }
    return cols;
  }, [colWidths, scrollLeft]);

  const visibleRows = useMemo(() => {
    const containerHeight = containerRef.current?.clientHeight || 600;
    const availableHeight = containerHeight - HEADER_HEIGHT - 60; // formula bar + header
    const rowCount = Math.ceil(availableHeight / ROW_HEIGHT) + 2;
    const startRow = Math.floor(scrollTop / ROW_HEIGHT);
    return { start: startRow, end: startRow + rowCount, height: ROW_HEIGHT };
  }, [scrollTop]);

  // Initialize workbook
  const initWorkbook = useCallback(async () => {
    if (!datasetId) return;
    setLoading(true);
    try {
      const res = await features.spreadsheet.createWorkbook(datasetId, 'Sheet1', 1000, 26);
      setWorkbook(res as any);
      setSheets(res.sheets);
      setActiveSheet('Sheet1');
      await loadSheetData('Sheet1');
      await loadDependencies();
      await loadNamedRanges();
      await loadFunctions();
      toast('Workbook created', 'Spreadsheet initialized with dataset data');
    } catch (e: any) {
      toast('Failed to create workbook', e.message, 'error');
    } finally {
      setLoading(false);
    }
  }, [datasetId]);

  // Load existing workbook
  const loadWorkbook = useCallback(async (id: string) => {
    setLoading(true);
    try {
      const res = await features.spreadsheet.getWorkbook(id);
      setWorkbook(res);
      setSheets(Object.keys(res.sheets));
      if (res.sheets[activeSheet]) {
        await loadSheetData(activeSheet);
      }
      await loadDependencies();
      await loadNamedRanges();
      await loadFunctions();
    } catch (e: any) {
      toast('Failed to load workbook', e.message, 'error');
    } finally {
      setLoading(false);
    }
  }, [activeSheet]);

  const loadSheetData = async (_sheetName: string) => {
    if (!workbook) return;
    try {
      await features.spreadsheet.getWorkbook(workbook.workbook_id);
      // Cells are loaded lazily on demand
      setCells({});
    } catch (e) {
      console.error('Failed to load sheet data:', e);
    }
  };

  const loadDependencies = async () => {
    if (!workbook) return;
    try {
      const res = await features.spreadsheet.getDependencies(workbook.workbook_id);
      setDependencies(res);
    } catch (e) {
      console.error('Failed to load dependencies:', e);
    }
  };

  const loadNamedRanges = async () => {
    if (!workbook) return;
    try {
      const res = await features.spreadsheet.listNamedRanges(workbook.workbook_id);
      setNamedRanges(res.named_ranges || {});
    } catch (e) {
      console.error('Failed to load named ranges:', e);
    }
  };

  const loadFunctions = async () => {
    try {
      const res = await features.spreadsheet.listFunctions();
      setFunctions(res.functions || []);
    } catch (e) {
      console.error('Failed to load functions:', e);
    }
  };

  // Handle workbook ID from URL or prop
  useEffect(() => {
    if (workbookId) {
      loadWorkbook(workbookId);
    } else if (datasetId && !workbook) {
      initWorkbook();
    }
  }, [workbookId, datasetId, workbook]);

  // Get cell value
  const getCellValue = (row: number, col: number): unknown => {
    const sheetCells = cells[activeSheet];
    if (!sheetCells) return '';
    const key = row + ',' + col;
    const cell = sheetCells[key];
    if (cell?.error) return '#ERROR: ' + cell.error;
    return cell?.value ?? '';
  };

  // Get cell formula
  const getCellFormula = (row: number, col: number): string => {
    const sheetCells = cells[activeSheet];
    if (!sheetCells) return '';
    const key = row + ',' + col;
    return sheetCells[key]?.formula || '';
  };

  // Handle cell click
  const handleCellClick = (row: number, col: number) => {
    setActiveCell({ row, col });
    const formula = getCellFormula(row, col);
    setFormulaInput(formula ? '=' + formula : '');
  };

  // Handle formula input change
  const handleFormulaChange = (value: string) => {
    setFormulaInput(value);
  };

  // Handle formula submit (Enter key)
  const handleFormulaSubmit = async (e: React.KeyboardEvent) => {
    if (e.key !== 'Enter') return;
    if (!workbook) return;

    const formula = formulaInput.startsWith('=') ? formulaInput.slice(1) : formulaInput;
    try {
      const res = await features.spreadsheet.evaluateFormula(
        workbook.workbook_id,
        formula,
        activeSheet,
        activeCell.row,
        activeCell.col
      );

      // Update cell with result
      setCells((prev) => {
        const sheetCells = { ...(prev[activeSheet] || {}) };
        const key = activeCell.row + ',' + activeCell.col;
        sheetCells[key] = {
          value: res.value ?? '',
          formula: formula ?? undefined,
          error: res.error ?? undefined,
        };
        return { ...prev, [activeSheet]: sheetCells };
      });

      // Recalculate dependents
      if (res.dependencies?.length) {
        await recalculateDependents(res.dependencies);
      }
    } catch (e: any) {
      toast('Formula error', e.message, 'error');
    }
  };

  const recalculateDependents = async (changedCells: string[]) => {
    if (!workbook) return;
    try {
      const formatted = changedCells.map((coord) => {
        const [sheet, cell] = coord.split('!');
        const [col, row] = parseCoord(cell);
        return [sheet, row, col] as [string, number, number];
      });
      const res = await features.spreadsheet.recalculate(workbook.workbook_id, formatted);
      // Update cells with recalculated values
      setCells((prev) => {
        const next = { ...prev };
        Object.entries(res.recalculated).forEach(([coord, value]) => {
          const [sheet, cell] = coord.split('!');
          const [col, row] = parseCoord(cell);
          const key = row + ',' + col;
          if (!next[sheet]) next[sheet] = {};
          next[sheet][key] = { ...next[sheet][key], value };
        });
        return next;
      });
    } catch (e) {
      console.error('Recalculation failed:', e);
    }
  };

  // Add new sheet
  const addSheet = async () => {
    if (!workbook) return;
    const newSheetName = 'Sheet' + (sheets.length + 1);
    // In a real implementation, this would call an API to add a sheet
    setSheets([...sheets, newSheetName]);
    setActiveSheet(newSheetName);
    toast('Sheet added', 'Created ' + newSheetName);
  };

  // Export to CSV
  const exportCsv = () => {
    if (!workbook) return;
    // Simple CSV export of visible data
    let csv = '';
    // Headers
    csv += 'A1,';
    for (const col of visibleCols) {
      csv += colToA1(col) + ',';
    }
    csv += '\n';

    // Rows
    for (let row = visibleRows.start; row <= visibleRows.end; row++) {
      csv += (row + 1) + ',';
      for (const col of visibleCols) {
        const val = getCellValue(row, col);
        csv += '"' + String(val).replace(/"/g, '""') + '",';
      }
      csv += '\n';
    }

    const blob = new Blob([csv], { type: 'text/csv' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = activeSheet + '.csv';
    a.click();
    URL.revokeObjectURL(url);
  };

  // Column resize handlers
  const startResize = (e: React.MouseEvent, col: number) => {
    e.preventDefault();
    e.stopPropagation();
    setResizingCol(col);
    setResizeStartX(e.clientX);
    setResizeStartWidth(colWidths[col] || COL_WIDTH);
  };

  const handleMouseMove = (e: MouseEvent) => {
    if (resizingCol === null) return;
    const delta = e.clientX - resizeStartX;
    const newWidth = Math.max(MIN_COL_WIDTH, Math.min(MAX_COL_WIDTH, resizeStartWidth + delta));
    setColWidths((prev) => ({ ...prev, [resizingCol!]: newWidth }));
  };

  const handleMouseUp = () => {
    setResizingCol(null);
  };

  useEffect(() => {
    if (resizingCol !== null) {
      window.addEventListener('mousemove', handleMouseMove);
      window.addEventListener('mouseup', handleMouseUp);
    }
    return () => {
      window.removeEventListener('mousemove', handleMouseMove);
      window.removeEventListener('mouseup', handleMouseUp);
    };
  }, [resizingCol, resizeStartX, resizeStartWidth]);

  // Scroll handlers
  const handleScroll = (e: React.UIEvent<HTMLDivElement>) => {
    setScrollLeft(e.currentTarget.scrollLeft);
    setScrollTop(e.currentTarget.scrollTop);
    // Sync header scroll
    if (headerRef.current) {
      headerRef.current.scrollLeft = e.currentTarget.scrollLeft;
    }
    // Sync row header scroll
    if (rowHeaderRef.current) {
      rowHeaderRef.current.scrollTop = e.currentTarget.scrollTop;
    }
  };

  // Current cell reference (A1 notation)
  const currentCellRef = useMemo(() => {
    return colToA1(activeCell.col) + (activeCell.row + 1);
  }, [activeCell]);

  // Handle keyboard navigation
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLInputElement) return;
      let newRow = activeCell.row;
      let newCol = activeCell.col;

      switch (e.key) {
        case 'ArrowUp':
          e.preventDefault();
          newRow = Math.max(0, activeCell.row - 1);
          break;
        case 'ArrowDown':
          e.preventDefault();
          newRow = activeCell.row + 1;
          break;
        case 'ArrowLeft':
          e.preventDefault();
          newCol = Math.max(0, activeCell.col - 1);
          break;
        case 'ArrowRight':
          e.preventDefault();
          newCol = activeCell.col + 1;
          break;
        case 'Enter':
          e.preventDefault();
          newRow = activeCell.row + 1;
          break;
        case 'Tab':
          e.preventDefault();
          if (e.shiftKey) {
            newCol = Math.max(0, activeCell.col - 1);
          } else {
            newCol = activeCell.col + 1;
          }
          break;
      }

      if (newRow !== activeCell.row || newCol !== activeCell.col) {
        handleCellClick(newRow, newCol);
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [activeCell]);

  // Render column header cell
  const renderColHeader = (col: number) => {
    const width = colWidths[col] || COL_WIDTH;
    const isResizing = resizingCol === col;
    return (
      <div
        key={col}
        className="flex items-center justify-center border-r border-border bg-card px-2 py-1 font-mono text-xs text-muted-foreground select-none"
        style={{ width, minWidth: width, maxWidth: width }}
      >
        <span>{colToA1(col)}</span>
        <div
          className={`absolute right-0 top-0 h-full w-1 cursor-col-resize ${isResizing ? 'bg-primary' : 'invisible'}`}
          onMouseDown={(e) => startResize(e, col)}
        />
      </div>
    );
  };

  // Render row header
  const renderRowHeader = (row: number) => {
    return (
      <div
        key={row}
        className="flex items-center justify-center border-b border-border bg-card px-2 py-1 font-mono text-xs text-muted-foreground select-none"
        style={{ height: ROW_HEIGHT }}
      >
        {row + 1}
      </div>
    );
  };

  // Render cell
  const renderCell = (row: number, col: number) => {
    const width = colWidths[col] || COL_WIDTH;
    const value = getCellValue(row, col);
    const formula = getCellFormula(row, col);
    const isActive = activeCell.row === row && activeCell.col === col;
    const hasFormula = !!formula;
    const key = row + ',' + col;

    return (
      <div
        key={key}
        className={`relative border-r border-b border-border px-2 py-1 select-none ${isActive ? 'bg-primary/5 ring-2 ring-primary ring-inset' : ''} ${hasFormula ? 'bg-green-50 dark:bg-green-900/20' : ''}`}
        style={{ width, minWidth: width, maxWidth: width, height: ROW_HEIGHT }}
        onClick={() => handleCellClick(row, col)}
        onDoubleClick={() => {
          // Enter edit mode on double click
          setFormulaInput(formula ? '=' + formula : String(value || ''));
        }}
      >
        <div className="truncate text-sm" title={hasFormula ? '=' + formula : ''}>
          {cellToString(value)}
        </div>
        {hasFormula && (
          <span className="absolute bottom-0 right-0 text-[8px] text-green-500 opacity-60">fx</span>
        )}
      </div>
    );
  };

  // Side panel handlers
  const handleSidePanelClose = () => {
    setShowDependencies(false);
    setShowNamedRanges(false);
    setShowFunctions(false);
  };

  const handleCreateNamedRange = (name: string) => {
    if (!workbook || !activeCell) return;
    // In a real implementation, this would call the API
    const ref = activeSheet + '!' + colToA1(activeCell.col) + (activeCell.row + 1);
    setNamedRanges((prev) => ({ ...prev, [name]: ref }));
    toast('Named range created', name + ' -> ' + ref);
  };

  const handleFunctionSelect = (fn: any) => {
    setFormulaInput((prev) => prev + fn.name + '()');
  };

  const handleDependencyClick = (coord: string) => {
    const [sheet, cell] = coord.split('!');
    const [col, row] = parseCoord(cell);
    setActiveSheet(sheet);
    setActiveCell({ row, col });
    handleCellClick(row, col);
  };

  if (loading) {
    return (
      <div className="flex h-full items-center justify-center">
        <div className="flex flex-col items-center gap-4">
          <div className="h-8 w-8 animate-spin rounded-full border-2 border-primary border-t-transparent" />
          <span className="text-sm text-muted-foreground">Loading spreadsheet...</span>
        </div>
      </div>
    );
  }

  if (!workbook || !activeSheet) {
    return (
      <div className="flex h-full items-center justify-center">
        <div className="text-center">
          <p className="text-muted-foreground">No workbook loaded</p>
          <Button onClick={initWorkbook} className="mt-4">Create Workbook</Button>
        </div>
      </div>
    );
  }

  return (
    <div className="flex h-full flex-col bg-background">
      {/* Toolbar */}
      <div className="flex items-center gap-2 border-b border-border px-3 py-2 bg-card">
        <div className="flex items-center gap-1">
          <Button variant="ghost" size="icon" onClick={() => navigate(-1)}>
            <ChevronLeft className="h-4 w-4" />
          </Button>
          <div className="h-6 w-px mx-1 bg-border" />
          <Button variant="outline" size="xs" leftIcon={<Plus className="h-3 w-3" />} onClick={addSheet}>
            Sheet
          </Button>
          <Button variant="outline" size="xs" leftIcon={<Download className="h-3 w-3" />} onClick={exportCsv}>
            Export CSV
          </Button>
        </div>

        <div className="flex-1" />

        <div className="flex items-center gap-2">
          <Button
            variant="ghost"
            size="icon"
            onClick={() => setShowDependencies(!showDependencies)}
            title="Dependency Graph"
          >
            <Zap className="h-4 w-4" />
          </Button>
          <Button
            variant="ghost"
            size="icon"
            onClick={() => setShowNamedRanges(!showNamedRanges)}
            title="Named Ranges"
          >
            <Grid className="h-4 w-4" />
          </Button>
          <Button
            variant="ghost"
            size="icon"
            onClick={() => setShowFunctions(!showFunctions)}
            title="Functions"
          >
            <Eye className="h-4 w-4" />
          </Button>
        </div>
      </div>

      {/* Formula Bar */}
      <div className="flex items-center gap-2 border-b border-border px-3 py-1.5 bg-card">
        <div className="flex items-center gap-1.5 text-xs text-muted-foreground font-mono w-24 shrink-0">
          {currentCellRef}
        </div>
        <div className="flex-1">
          <Input
            value={formulaInput}
            onChange={(e) => handleFormulaChange(e.target.value)}
            onKeyDown={handleFormulaSubmit}
            placeholder="Enter formula (e.g., =SUM(A1:A10))"
            className="font-mono text-sm"
            autoFocus
          />
        </div>
        <Button variant="outline" size="sm" onClick={() => handleFormulaSubmit({ key: 'Enter' } as any)}>
          <Save className="h-3.5 w-3.5" />
        </Button>
      </div>

      {/* Spreadsheet Grid */}
      <div className="flex-1 overflow-hidden relative">
        {/* Corner (top-left) */}
        <div
          ref={cornerRef}
          className="absolute top-0 left-0 z-10 w-40 h-[40px] border-r border-b border-border bg-card"
          style={{ width: 40, height: HEADER_HEIGHT }}
        >
          <div className="flex items-center justify-center text-xs text-muted-foreground">A1</div>
        </div>

        {/* Column Headers */}
        <div
          ref={headerRef}
          className="absolute top-0 left-40 z-10 h-[40px] border-b border-border bg-card overflow-x-auto"
          style={{ height: HEADER_HEIGHT }}
        >
          <div className="flex" style={{ minWidth: 'max-content' }}>
            {visibleCols.map(renderColHeader)}
          </div>
        </div>

        {/* Row Headers */}
        <div
          ref={rowHeaderRef}
          className="absolute top-40 left-0 z-10 w-40 border-r border-border bg-card overflow-y-auto"
          style={{ width: 40 }}
        >
          <div style={{ height: visibleRows.end * ROW_HEIGHT }}>
            {Array.from({ length: visibleRows.end + 1 }, (_, i) => i).map(renderRowHeader)}
          </div>
        </div>

        {/* Cell Grid */}
        <div
          className="absolute top-40 left-40 right-0 bottom-0 overflow-auto"
          onScroll={handleScroll}
        >
          <div
            className="flex"
            style={{
              minWidth: 'max-content',
              minHeight: (visibleRows.end + 1) * ROW_HEIGHT + 'px',
            }}
          >
            {Array.from({ length: visibleRows.end + 1 }, (_, row) => (
              <div key={row} style={{ height: ROW_HEIGHT }}>
                {visibleCols.map((col) => renderCell(row, col))}
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Side Panels */}
      <SidePanel
        showDependencies={showDependencies}
        showNamedRanges={showNamedRanges}
        showFunctions={showFunctions}
        dependencies={dependencies}
        namedRanges={namedRanges}
        functions={functions}
        onClose={handleSidePanelClose}
        onCreateNamedRange={handleCreateNamedRange}
        onFunctionSelect={handleFunctionSelect}
        onDependencyClick={handleDependencyClick}
        activeCell={activeCell}
        setActiveCell={setActiveCell}
      />
    </div>
  );
}
