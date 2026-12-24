import { useEffect, useCallback } from 'react';
import { isEditableTarget } from '../utils';

export const useKeyboardShortcut = (
  key: string,
  handler: (e: KeyboardEvent) => void,
  metaKey = false
) => {
  const handleKeyDown = useCallback(
    (e: KeyboardEvent) => {
      if (e.isComposing || e.keyCode === 229) {
        return;
      }

      if (isEditableTarget(e.target)) {
        return;
      }

      const matchesKey = e.key === key;
      const matchesMeta = !metaKey || (e.metaKey || e.ctrlKey);

      if (matchesKey && matchesMeta) {
        e.preventDefault();
        handler(e);
      }
    },
    [key, handler, metaKey]
  );

  useEffect(() => {
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [handleKeyDown]);
};
