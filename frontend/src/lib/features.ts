import { api } from './api';
import type {
  ProjectItem, DatasetItem, Preview, ProfileColumn, QualityResult,
  ChartData, ChartItem, ChartRecommendation, ChartSchemaColumn,
  SQLQueryItem, SQLResult, SQLTableSchema, SQLSnippet,
  StatsDescriptiveResult, CorrelationPair, StatsTestResult, RegressionResult, TimeSeriesResult,
  MLTrainResult, MLModelRecord, NotebookItem, NotebookRunOutput,
  AIMessage, Conversation, ReportItem, DashboardItem, JobItem,
  SearchResult, User,
} from './types';

export interface CleanResponse {
  dataset: DatasetItem;
  preview: Preview;
  quality: QualityResult;
}

export interface TransformResponse extends CleanResponse {
  transformation_id: string;
}

export const features = {
  auth: {
    login: (email: string, password: string) =>
      api<{ access_token: string; token_type: string; user: User }>('/auth/login', { method: 'POST', body: { email, password } }),
    register: (name: string, email: string, password: string) =>
      api<{ access_token: string; token_type: string; user: User }>('/auth/register', { method: 'POST', body: { name, email, password } }),
    me: () => api<{ user: User }>('/auth/me'),
  },

  users: {
    projects: () => api<{ projects: ProjectItem[] }>('/users/projects').then((r) => r.projects),
    update: (body: Partial<{ name: string; avatar_color: string }>) =>
      api<{ user: User }>('/users/me', { method: 'PATCH', body }).then((r) => r.user),
  },

  projects: {
    list: () => api<{ projects: ProjectItem[] }>('/projects').then((r) => r.projects),
    get: (id: string) => api<{ project: ProjectItem }>(`/projects/${id}`).then((r) => r.project),
    create: (name: string, description?: string) =>
      api<{ project: ProjectItem }>('/projects', { method: 'POST', body: { name, description: description ?? null } }).then((r) => r.project),
    update: (id: string, body: Partial<{ name: string; description: string; is_archived: boolean; is_favorite: boolean }>) =>
      api<{ project: ProjectItem }>(`/projects/${id}`, { method: 'PATCH', body }).then((r) => r.project),
    remove: (id: string) => api<{ ok: boolean }>(`/projects/${id}`, { method: 'DELETE' }),
    duplicate: (id: string) => api<{ project: ProjectItem }>(`/projects/${id}/duplicate`, { method: 'POST' }).then((r) => r.project),
  },

  datasets: {
    demos: () => api<{ datasets: { name: string; description: string }[] }>('/datasets/demo-list').then((r) => r.datasets),
    upload: (file: File, projectId: string, extra: File[] = []) => {
      const form = new FormData();
      form.append('file', file);
      form.append('project_id', projectId);
      for (const f of extra) form.append('files', f);
      return api<{ dataset: DatasetItem; preview: Preview }>('/datasets/upload', { method: 'POST', form });
    },
    importDemo: (name: string, projectId: string) =>
      api<{ dataset: DatasetItem; preview: Preview }>('/datasets/import-demo', { method: 'POST', body: { name, project_id: projectId } }),
    list: () => api<{ datasets: DatasetItem[] }>('/datasets').then((r) => r.datasets),
    get: (id: string) => api<{ dataset: DatasetItem }>(`/datasets/${id}`).then((r) => r.dataset),
    preview: (id: string, limit = 100, start = 0) =>
      api<Preview>(`/datasets/${id}/preview`, { method: 'POST', body: { limit: Math.min(limit, 500), start } }),
    profile: (id: string, refresh = false) =>
      api<{ profile: { row_count: number; column_count: number; null_cells: number; null_pct: number; columns: ProfileColumn[] }; quality: QualityResult; dataset: DatasetItem }>(
        `/datasets/${id}/profile${refresh ? '?refresh=true' : ''}`,
      ),
    clean: (id: string, operations: Record<string, unknown>[], note?: string) =>
      api<CleanResponse>(`/datasets/${id}/clean`, { method: 'POST', body: { operations, note: note ?? null } }),
    transform: (id: string, steps: Record<string, unknown>[], note?: string) =>
      api<TransformResponse>(`/datasets/${id}/transform`, { method: 'POST', body: { steps, note: note ?? null } }),
    versions: (id: string) =>
      api<{ versions: { id: string; version: number; note: string; created_at: string }[] }>(`/datasets/${id}/versions`).then((r) => r.versions),
    restore: (id: string, versionId: string) =>
      api<{ dataset: DatasetItem; preview: Preview }>(`/datasets/${id}/restore/${versionId}`, { method: 'POST' }),
    update: (id: string, body: Partial<{ name: string; description: string; tags: string[]; is_favorite: boolean }>) =>
      api<{ dataset: DatasetItem }>(`/datasets/${id}`, { method: 'PATCH', body }).then((r) => r.dataset),
    remove: (id: string) => api<{ ok: boolean }>(`/datasets/${id}`, { method: 'DELETE' }),
  },

  sql: {
    run: (opts: { sql: string; dataset_ids: string[]; save?: boolean; save_name?: string; project_id?: string; limit?: number }) =>
      api<SQLResult>('/sql/run', { method: 'POST', body: { ...opts, save: opts.save ?? false, save_name: opts.save_name ?? 'Untitled query', limit: opts.limit ?? 10000 } }),
    schema: () => api<{ tables: SQLTableSchema[] }>('/sql/schema').then((r) => r.tables),
    history: () => api<{ queries: SQLQueryItem[] }>('/sql/history').then((r) => r.queries),
    queries: () => api<{ queries: SQLQueryItem[] }>('/sql/queries').then((r) => r.queries),
    snippets: () => api<{ snippets: SQLSnippet[] }>('/sql/snippets').then((r) => r.snippets),
    snapshot: (opts: { sql: string; dataset_ids: string[]; project_id?: string; save_name?: string }) =>
      api<{ query: SQLQueryItem }>('/sql/snapshot', { method: 'POST', body: opts }),
  },

  charts: {
    schema: (datasetId: string) => api<{ columns: ChartSchemaColumn[] }>(`/charts/schema?dataset_id=${datasetId}`).then((r) => r.columns),
    recommend: (datasetId: string) =>
      api<{ recommendations: ChartRecommendation[] }>(`/charts/recommend?dataset_id=${datasetId}`).then((r) => r.recommendations),
    build: (datasetId: string, chartType: string, config: Record<string, unknown>) =>
      api<{ data: ChartData | null; error?: string | null; chart_type: string }>(`/charts/build?dataset_id=${datasetId}`, {
        method: 'POST',
        body: { chart_type: chartType, config, name: '', save: false },
      }),
    save: (datasetId: string, chartType: string, config: Record<string, unknown>, name: string) =>
      api<{ chart: ChartItem }>(`/charts/save?dataset_id=${datasetId}`, {
        method: 'POST',
        body: { chart_type: chartType, config, name, save: true },
      }).then((r) => r.chart),
    list: () => api<{ charts: ChartItem[] }>('/charts/saved').then((r) => r.charts),
    remove: (id: string) => api<{ ok: boolean }>(`/charts/${id}`, { method: 'DELETE' }),
  },

  stats: {
    descriptive: (datasetId: string, columns = '') =>
      api<{ result: StatsDescriptiveResult }>(`/statistics/descriptive?dataset_id=${datasetId}${columns ? `&columns=${encodeURIComponent(columns)}` : ''}`).then((r) => r.result),
    correlation: (datasetId: string, columns = '', method = 'pearson') =>
      api<{ result: { pairs: CorrelationPair[]; method: string } }>(
        `/statistics/correlation?dataset_id=${datasetId}${columns ? `&columns=${encodeURIComponent(columns)}` : ''}&method=${method}`,
      ).then((r) => r.result),
    test: (datasetId: string, test: string, params: Record<string, unknown>) =>
      api<{ result: StatsTestResult; analysis_id: string }>('/statistics/test', { method: 'POST', body: { test, params, dataset_id: datasetId } }).then((r) => r.result),
    regression: (datasetId: string, target: string, features = '') =>
      api<{ result: RegressionResult }>(
        `/statistics/linear-regression?dataset_id=${datasetId}&target=${encodeURIComponent(target)}${features ? `&features=${features.split(',').map(encodeURIComponent).join(',')}` : ''}`,
      ).then((r) => r.result),
    timeSeries: (datasetId: string, dateColumn: string, valueColumn: string, window = 7) =>
      api<{ result: TimeSeriesResult }>(
        `/statistics/time-series?dataset_id=${datasetId}&date_column=${encodeURIComponent(dateColumn)}&value_column=${encodeURIComponent(valueColumn)}&window=${window}`,
      ).then((r) => r.result),
    history: (datasetId: string) =>
      api<{ analyses: { id: string; kind: string; created_at: string }[] }>(`/statistics/history?dataset_id=${datasetId}`).then((r) => r.analyses),
  },

  ml: {
    train: (datasetId: string, target: string, body: Partial<{ features: string[]; task: string; algorithms: string[]; test_size: number }>) =>
      api<{ result: MLTrainResult; model_id: string }>(`/ml/train?dataset_id=${datasetId}&target=${encodeURIComponent(target)}`, { method: 'POST', body, timeout: 300000 }).then((r) => r.result),
    models: () => api<{ models: MLModelRecord[] }>('/ml/models').then((r) => r.models),
  },

  notebooks: {
    list: () => api<{ notebooks: NotebookItem[] }>('/notebooks').then((r) => r.notebooks),
    create: (name: string, projectId: string) => api<{ notebook: NotebookItem }>('/notebooks', { method: 'POST', body: { name, project_id: projectId } }).then((r) => r.notebook),
    get: (id: string) => api<{ notebook: NotebookItem }>(`/notebooks/${id}`).then((r) => r.notebook),
    update: (id: string, body: Partial<{ name: string; cells: unknown[] }>) =>
      api<{ notebook: NotebookItem }>(`/notebooks/${id}`, { method: 'PATCH', body }).then((r) => r.notebook),
    remove: (id: string) => api<{ ok: boolean }>(`/notebooks/${id}`, { method: 'DELETE' }),
    run: (id: string, code: string, datasetId: string) =>
      api<{ output: NotebookRunOutput }>(`/notebooks/${id}/run-cell`, { method: 'POST', body: { code, dataset_id: datasetId }, timeout: 180000 }).then((r) => r.output),
  },

  ai: {
    conversations: () => api<{ conversations: Conversation[] }>('/ai/conversations').then((r) => r.conversations),
    createConversation: () => api<{ conversation: Conversation }>('/ai/conversations', { method: 'POST' }).then((r) => r.conversation),
    getConversation: (id: string) =>
      api<{ conversation: Conversation; messages: AIMessage[] }>(`/ai/conversations/${id}`).then((r) => ({ ...r.conversation, messages: r.messages })),
    ask: (datasetId: string, message: string, conversationId: string) =>
      api<{ message: AIMessage; conversation: Conversation }>('/ai/ask', {
        method: 'POST',
        body: { message, dataset_id: datasetId, conversation_id: conversationId ?? null },
        timeout: 180000,
      }),
  },

  reports: {
    create: (projectId: string, name: string, description?: string, template = 'default') =>
      api<{ report: ReportItem }>('/reports', { method: 'POST', body: { project_id: projectId, name, description: description ?? null, template } }).then((r) => r.report),
    get: (id: string) => api<{ report: ReportItem }>(`/reports/${id}`).then((r) => r.report),
    update: (id: string, body: Partial<{ name: string; description: string; sections: unknown[]; template: string }>) =>
      api<{ report: ReportItem }>(`/reports/${id}`, { method: 'PATCH', body }).then((r) => r.report),
    previewHtml: (id: string) => api<{ html: string }>(`/reports/${id}/preview`, { method: 'POST' }).then((r) => r.html),
    export: (id: string, format: 'html' | 'pdf' | 'markdown' | 'docx') =>
      api<{ file: string; url: string; format: string }>(`/reports/${id}/export?format=${format}`, { method: 'POST' }),
    remove: (id: string) => api<{ ok: boolean }>(`/reports/${id}`, { method: 'DELETE' }),
    list: () => api<{ reports: ReportItem[] }>('/reports').then((r) => r.reports),
  },

  dashboards: {
    list: () => api<{ dashboards: DashboardItem[] }>('/dashboards').then((r) => r.dashboards),
    create: (projectId: string, name: string, description?: string) =>
      api<{ dashboard: DashboardItem }>('/dashboards', { method: 'POST', body: { project_id: projectId, name, description: description ?? null } }).then((r) => r.dashboard),
    get: (id: string) => api<{ dashboard: DashboardItem }>(`/dashboards/${id}`).then((r) => r.dashboard),
    update: (id: string, body: Partial<{ name: string; description: string; layout: unknown[] }>) =>
      api<{ dashboard: DashboardItem }>(`/dashboards/${id}`, { method: 'PATCH', body }).then((r) => r.dashboard),
    remove: (id: string) => api<{ ok: boolean }>(`/dashboards/${id}`, { method: 'DELETE' }),
  },

  exportData: {
    run: (body: { format: string; dataset_id?: string; query_id?: string; sql?: string; project_id?: string; limit?: number }) =>
      api<{ file: string; url: string; format: string }>('/export', { method: 'POST', body: { ...body, limit: body.limit ?? 100000 } }),
  },

  jobs: {
    list: () => api<{ jobs: JobItem[] }>('/jobs').then((r) => r.jobs),
  },

  search: {
    all: (q: string) => api<{ results: SearchResult }>(`/search?q=${encodeURIComponent(q)}`).then((r) => r.results),
  },

  spreadsheet: {
    createWorkbook: (datasetId: string, sheetName = 'Sheet1', rows = 100, cols = 26) =>
      api<{ workbook_id: string; sheets: string[]; message: string }>('/spreadsheet/workbook', {
        method: 'POST',
        body: { dataset_id: datasetId, sheet_name: sheetName, rows, cols },
      }),
    getWorkbook: (workbookId: string) =>
      api<{ workbook_id: string; sheets: Record<string, { rows: number; cols: number; formulas: number }>; named_ranges: string[] }>(`/spreadsheet/workbook/${workbookId}`),
    evaluateFormula: (workbookId: string, formula: string, sheetName: string, row: number, col: number) =>
      api<{ value: unknown; error: string | null; dependencies: string[]; dependents: string[] }>(`/spreadsheet/workbook/${workbookId}/evaluate`, {
        method: 'POST',
        body: { formula, sheet_name: sheetName, row, col },
      }),
    setCell: (workbookId: string, sheetName: string, row: number, col: number, value: unknown, formula?: string) =>
      api<{ value: unknown; recalculated: Record<string, unknown>; error: string | null }>(`/spreadsheet/workbook/${workbookId}/cell`, {
        method: 'POST',
        body: { workbook_id: workbookId, sheet_name: sheetName, row, col, value, formula },
      }),
    recalculate: (workbookId: string, changedCells: [string, number, number][]) =>
      api<{ recalculated: Record<string, unknown>; count: number }>(`/spreadsheet/workbook/${workbookId}/recalculate`, {
        method: 'POST',
        body: { changed_cells: changedCells },
      }),
    getDependencies: (workbookId: string) =>
      api<{ nodes: { id: string; label: string; formula: string; type: string }[]; edges: { from: string; to: string }[] }>(`/spreadsheet/workbook/${workbookId}/dependencies`),
    createNamedRange: (workbookId: string, name: string, sheetName: string, startRow: number, startCol: number, endRow: number, endCol: number) =>
      api<{ name: string; reference: string }>(`/spreadsheet/workbook/${workbookId}/named-range`, {
        method: 'POST',
        body: { workbook_id: workbookId, name, sheet_name: sheetName, start_row: startRow, start_col: startCol, end_row: endRow, end_col: endCol },
      }),
    listNamedRanges: (workbookId: string) =>
      api<{ named_ranges: Record<string, string> }>(`/spreadsheet/workbook/${workbookId}/named-ranges`),
    autocomplete: (workbookId: string, sheetName: string, partial: string, row: number, col: number) =>
      api<{ suggestions: { label: string; type: string; detail: string; documentation?: string }[] }>(`/spreadsheet/workbook/${workbookId}/autocomplete`, {
        method: 'POST',
        body: { workbook_id: workbookId, sheet_name: sheetName, partial, row, col },
      }),
    listFunctions: () =>
      api<{ functions: { name: string; min_args: number; max_args: number; variadic: boolean; categories: string[] }[]; categories: Record<string, { name: string; min_args: number; max_args: number; variadic: boolean; categories: string[] }[]> }>('/spreadsheet/functions'),
  },
};

export function blobDownload(url: string, fallbackName = 'export') {
  const a = document.createElement('a');
  a.href = url;
  a.download = fallbackName;
  document.body.appendChild(a);
  a.click();
  a.remove();
}
