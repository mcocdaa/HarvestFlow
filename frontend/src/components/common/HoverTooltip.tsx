import React, { useCallback, useEffect, useId, useLayoutEffect, useRef, useState } from 'react';

interface HoverTooltipProps {
  content: React.ReactNode;
  children: React.ReactElement;
  className?: string;
}

const VIEWPORT_PADDING = 8;
const VERTICAL_GAP = 6;

const HoverTooltip: React.FC<HoverTooltipProps> = ({ content, children, className }) => {
  const triggerRef = useRef<HTMLSpanElement | null>(null);
  const popoverRef = useRef<HTMLSpanElement | null>(null);
  const [open, setOpen] = useState(false);
  const [coords, setCoords] = useState<{ top: number; left: number }>({ top: 0, left: 0 });
  const tooltipId = useId();

  const updatePosition = useCallback(() => {
    const triggerEl = triggerRef.current;
    const popoverEl = popoverRef.current;
    if (!triggerEl || !popoverEl) return;

    const triggerRect = triggerEl.getBoundingClientRect();
    const popRect = popoverEl.getBoundingClientRect();
    const popWidth = popRect.width || 120;
    const popHeight = popRect.height || 28;

    let left = triggerRect.left + triggerRect.width / 2 - popWidth / 2;
    left = Math.max(
      VIEWPORT_PADDING,
      Math.min(left, window.innerWidth - popWidth - VIEWPORT_PADDING)
    );

    let top = triggerRect.top - popHeight - VERTICAL_GAP;
    if (top < VIEWPORT_PADDING) {
      top = triggerRect.bottom + VERTICAL_GAP;
    }

    setCoords({ top, left });
  }, []);

  useLayoutEffect(() => {
    if (!open) return;
    const popoverEl = popoverRef.current;
    if (!popoverEl) return;
    try {
      if (typeof popoverEl.showPopover === 'function' && !popoverEl.matches(':popover-open')) {
        popoverEl.showPopover();
      }
    } catch {
      // Ignore environments without top-layer popover API support
    }
    updatePosition();
    return () => {
      try {
        if (typeof popoverEl.hidePopover === 'function' && popoverEl.matches(':popover-open')) {
          popoverEl.hidePopover();
        }
      } catch {
        // Ignore environments without top-layer popover API support
      }
    };
  }, [open, updatePosition]);

  useEffect(() => {
    if (!open) return;
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        event.stopPropagation();
        setOpen(false);
      }
    };
    window.addEventListener('keydown', handleKeyDown, true);
    return () => window.removeEventListener('keydown', handleKeyDown, true);
  }, [open]);

  return (
    <span
      ref={triggerRef}
      className={`flow-tooltip-trigger${className ? ` ${className}` : ''}`}
      aria-describedby={open ? tooltipId : undefined}
      onMouseEnter={() => setOpen(true)}
      onMouseLeave={() => setOpen(false)}
      onFocus={() => setOpen(true)}
      onBlur={() => setOpen(false)}
    >
      {children}
      {open && (
        <span
          ref={popoverRef}
          id={tooltipId}
          role="tooltip"
          popover="manual"
          className="flow-popover-tooltip is-open"
          style={{ top: coords.top, left: coords.left }}
        >
          {content}
        </span>
      )}
    </span>
  );
};

export default HoverTooltip;
