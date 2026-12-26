import { useState } from 'react';
import { useDashboardCustomization } from '../context/DashboardCustomizationContext';

/**
 * Responsive, drag-and-drop capable dashboard grid consuming column count,
 * widget order, full-width spans, and visibility from DashboardCustomizationContext.
 */
export default function CustomizableGrid({ items = [] }) {
  const {
    columns,
    editLayoutMode,
    widgetOrder,
    widgetSizes,
    visibility,
    reorderWidgets,
  } = useDashboardCustomization();

  const [draggedId, setDraggedId] = useState(null);
  const [dragOverId, setDragOverId] = useState(null);

  const itemMap = new Map(items.map((item) => [item.id, item]));
  const orderedIds = [
    ...widgetOrder.filter((id) => itemMap.has(id)),
    ...items.map((i) => i.id).filter((id) => !widgetOrder.includes(id)),
  ];

  const visibleItems = orderedIds
    .filter((id) => visibility[id] ?? true)
    .map((id) => itemMap.get(id));

  const gridClass =
    columns === 1
      ? 'grid-cols-1'
      : columns === 3
      ? 'grid-cols-1 md:grid-cols-2 xl:grid-cols-3'
      : 'grid-cols-1 xl:grid-cols-2';

  const spanClassFor = (id) => {
    const size = widgetSizes[id];
    if (size?.fullWidth) {
      if (columns === 3) return 'md:col-span-2 xl:col-span-3';
      if (columns === 2) return 'xl:col-span-2';
      return 'col-span-1';
    }
    const span = size?.colSpan || 1;
    if (columns === 3 && span >= 2) return 'md:col-span-2';
    return '';
  };

  if (visibleItems.length === 0) {
    return (
      <div className="panel p-8 text-center text-xs text-[var(--text-muted)]">
        All widgets are currently hidden. Open <strong>Customize Dashboard</strong> → <strong>Show/Hide</strong> to restore visualizations.
      </div>
    );
  }

  return (
    <div className={`grid ${gridClass} gap-4`}>
      {visibleItems.map((item) => {
        const isOver = dragOverId === item.id && draggedId !== item.id;
        return (
          <div
            key={item.id}
            draggable={editLayoutMode}
            onDragStart={(e) => {
              if (!editLayoutMode) return;
              setDraggedId(item.id);
              e.dataTransfer.effectAllowed = 'move';
            }}
            onDragOver={(e) => {
              if (!editLayoutMode) return;
              e.preventDefault();
              setDragOverId(item.id);
            }}
            onDragLeave={() => {
              if (dragOverId === item.id) setDragOverId(null);
            }}
            onDrop={(e) => {
              if (!editLayoutMode) return;
              e.preventDefault();
              if (draggedId && draggedId !== item.id) {
                reorderWidgets(draggedId, item.id);
              }
              setDraggedId(null);
              setDragOverId(null);
            }}
            onDragEnd={() => {
              setDraggedId(null);
              setDragOverId(null);
            }}
            className={`${spanClassFor(item.id)} transition-all ${
              editLayoutMode ? 'cursor-grab active:cursor-grabbing' : ''
            } ${isOver ? 'ring-2 ring-[#8B5CF6] rounded-2xl' : ''}`}
          >
            {item.render()}
          </div>
        );
      })}
    </div>
  );
}
