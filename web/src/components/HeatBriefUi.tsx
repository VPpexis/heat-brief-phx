'use client';

import { createContext, useCallback, useContext, useMemo, useRef, useState, type ReactNode } from 'react';
import type { LayerKey } from '@/lib/scales';

/** Imperative map actions that other sections can trigger (Show on map, Fit AOI). */
export interface MapApi {
  focusSite(siteId: string): void;
  fitAoi(): void;
}

interface UiState {
  layer: LayerKey;
  setLayer(layer: LayerKey): void;
  /** Site highlighted in the ledger and on the map pin. */
  selectedSiteId: string | null;
  registerMapApi(api: MapApi | null): void;
  /** From a map pin: highlight the Site and bring its ledger column into view. */
  selectSiteFromMap(siteId: string): void;
  /** From a ledger column: highlight the Site and move the map to it. */
  showSiteOnMap(siteId: string): void;
  /** From the Heat Zones section: switch the map layer and scroll to the plate. */
  showLayerOnMap(layer: LayerKey): void;
}

const UiContext = createContext<UiState | null>(null);

function prefersReducedMotion(): boolean {
  return typeof window !== 'undefined' && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

function scrollBehavior(): ScrollBehavior {
  return prefersReducedMotion() ? 'auto' : 'smooth';
}

function scrollToElement(el: HTMLElement | null) {
  if (!el) return;
  el.scrollIntoView({ behavior: scrollBehavior(), block: 'start' });
}

export function HeatBriefProvider({ children }: { children: ReactNode }) {
  const [layer, setLayer] = useState<LayerKey>('severity');
  const [selectedSiteId, setSelectedSiteId] = useState<string | null>(null);
  const apiRef = useRef<MapApi | null>(null);

  const registerMapApi = useCallback((api: MapApi | null) => {
    apiRef.current = api;
  }, []);

  const selectSiteFromMap = useCallback((siteId: string) => {
    setSelectedSiteId(siteId);
    // Let the selection state render first so the column is styled when it arrives.
    window.requestAnimationFrame(() => {
      const el = document.getElementById(`site-${siteId}`);
      if (!el) return;
      scrollToElement(el);
      el.focus({ preventScroll: true });
    });
  }, []);

  const showSiteOnMap = useCallback((siteId: string) => {
    setSelectedSiteId(siteId);
    scrollToElement(document.getElementById('map-plate'));
    apiRef.current?.focusSite(siteId);
  }, []);

  const showLayerOnMap = useCallback((next: LayerKey) => {
    setLayer(next);
    scrollToElement(document.getElementById('map-plate'));
  }, []);

  const value = useMemo<UiState>(
    () => ({ layer, setLayer, selectedSiteId, registerMapApi, selectSiteFromMap, showSiteOnMap, showLayerOnMap }),
    [layer, selectedSiteId, registerMapApi, selectSiteFromMap, showSiteOnMap, showLayerOnMap],
  );

  return <UiContext.Provider value={value}>{children}</UiContext.Provider>;
}

export function useHeatBriefUi(): UiState {
  const ctx = useContext(UiContext);
  if (!ctx) throw new Error('useHeatBriefUi must be used inside HeatBriefProvider');
  return ctx;
}
