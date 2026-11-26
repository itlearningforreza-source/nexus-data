import React from 'react';
import { EyeOff, Trash2 } from 'lucide-react';
import { Button, Input } from '@/components/ui';

export interface SidePanelProps {
  showDependencies: boolean;
  showNamedRanges: boolean;
  showFunctions: boolean;
  dependencies: { nodes: any[]; edges: any[] };
  namedRanges: Record<string, string>;
  functions: any[];
  onClose: () => void;
  onCreateNamedRange: (name: string) => void;
  onFunctionSelect: (fn: any) => void;
  onDependencyClick: (coord: string) => void;
  activeCell: { row: number; col: number } | null;
  setActiveCell: (cell: { row: number; col: number }) => void;
}

export function SidePanel({
  showDependencies,
  showNamedRanges,
  showFunctions,
  dependencies,
  namedRanges,
  functions,
  onClose,
  onCreateNamedRange,
  onFunctionSelect,
  onDependencyClick,
}: SidePanelProps) {
  if (!showDependencies && !showNamedRanges && !showFunctions) {
    return null;
  }

  return (
    <div className="fixed inset-0 z-40 flex">
      <div className="fixed inset-0 bg-black/50" onClick={onClose} />
      <div className="ml-auto w-96 h-full bg-card border-l border-border overflow-y-auto p-4">
        <div className="flex items-center justify-between mb-4">
          <h3 className="font-semibold">
            {showDependencies && 'Dependency Graph'}
            {showNamedRanges && 'Named Ranges'}
            {showFunctions && 'Functions'}
          </h3>
          <Button variant="ghost" size="icon" onClick={onClose}>
            <EyeOff className="h-4 w-4" />
          </Button>
        </div>

        {showDependencies && (
          <DependencyPanel
            dependencies={dependencies}
            onDependencyClick={onDependencyClick}
            onClose={onClose}
          />
        )}

        {showNamedRanges && (
          <NamedRangesPanel
            namedRanges={namedRanges}
            onCreate={onCreateNamedRange}
            onClose={onClose}
          />
        )}

        {showFunctions && (
          <FunctionsPanel
            functions={functions}
            onSelect={onFunctionSelect}
            onClose={onClose}
          />
        )}
      </div>
    </div>
  );
}

function DependencyPanel({
  dependencies,
  onDependencyClick,
  onClose,
}: {
  dependencies: { nodes: any[]; edges: any[] };
  onDependencyClick: (coord: string) => void;
  onClose: () => void;
}) {
  return (
    <div className="space-y-2">
      <p className="text-xs text-muted-foreground">
        {dependencies.nodes.length} formula cells, {dependencies.edges.length} dependencies
      </p>
      <div className="h-[300px] overflow-auto">
        <div className="space-y-1">
          {dependencies.nodes.map((node) => (
            <div key={node.id} className="p-2 rounded border border-border bg-muted/30 text-xs font-mono">
              <div className="font-medium">{node.label}</div>
              <div className="text-muted-foreground">{node.formula}</div>
              <div className="flex gap-2 mt-1">
                {dependencies.edges
                  .filter((e) => e.from === node.id)
                  .map((e) => (
                    <span
                      key={e.to}
                      className="text-primary hover:underline cursor-pointer"
                      onClick={() => {
                        onDependencyClick(e.to);
                        onClose();
                      }}
                    >
                      → {e.to}
                    </span>
                  ))}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

function NamedRangesPanel({
  namedRanges,
  onCreate,
}: {
  namedRanges: Record<string, string>;
  onCreate: (name: string) => void;
  onClose: () => void;
}) {
  const [inputValue, setInputValue] = React.useState('');

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && inputValue.trim()) {
      onCreate(inputValue.trim());
      setInputValue('');
    }
  };

  return (
    <div className="space-y-2">
      <div className="flex gap-2 mb-2">
        <Input
          placeholder="Range name"
          className="flex-1"
          value={inputValue}
          onChange={(e) => setInputValue(e.target.value)}
          onKeyDown={handleKeyDown}
        />
        <Button size="sm" onClick={() => inputValue.trim() && onCreate(inputValue.trim())}>
          Create
        </Button>
      </div>
      <div className="space-y-1">
        {Object.entries(namedRanges).map(([name, ref]) => (
          <div key={name} className="flex items-center justify-between p-2 rounded border border-border bg-muted/30 text-xs">
            <span className="font-medium">{name}</span>
            <span className="text-muted-foreground font-mono">{ref}</span>
            <Button variant="ghost" size="icon" className="h-5 w-5">
              <Trash2 className="h-3 w-3" />
            </Button>
          </div>
        ))}
      </div>
    </div>
  );
}

function FunctionsPanel({
  functions,
  onSelect,
  onClose,
}: {
  functions: any[];
  onSelect: (fn: any) => void;
  onClose: () => void;
}) {
  const [search, setSearch] = React.useState('');

  const filteredFunctions = functions.filter((fn) =>
    fn.name.toLowerCase().includes(search.toLowerCase())
  );

  return (
    <div className="space-y-2">
      <Input
        placeholder="Search functions..."
        className="mb-2"
        value={search}
        onChange={(e) => setSearch(e.target.value)}
      />
      <div className="h-[300px] overflow-auto">
        <div className="space-y-1">
          {filteredFunctions.map((fn) => (
            <div
              key={fn.name}
              className="p-2 rounded border border-border bg-muted/30 text-xs cursor-pointer hover:bg-muted/50"
              onClick={() => {
                onSelect(fn);
                onClose();
              }}
            >
              <div className="font-medium text-primary">{fn.name}</div>
              <div className="text-muted-foreground">{fn.categories.join(', ')}</div>
              <div className="text-[10px] text-muted-foreground">
                Args: {fn.min_args} - {fn.max_args === -1 ? '∞' : fn.max_args} {fn.variadic ? ' (variadic)' : ''}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
