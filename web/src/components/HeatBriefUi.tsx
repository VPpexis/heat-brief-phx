'use client';

import { createContext, useCallback, useContext, useMemo, useRef, useState, type ReactNode } from 'react';
import type { LayerKey } from '@/lib/scales';
import type { Observation, StudyDateOption } from '@/lib/types';

/** Imperative map actions that other sections can trigger (Show on map, Fit AOI). */
export interface MapApi {
  focusSite(siteId: string): void;
  fitAoi(): void;
}

interface UiState {
  layer: LayerKey;
  setLayer(layer: LayerKey): void;
  /** Every Study Date in the bundle, ascending. */
  dates: StudyDateOption[];
  /** Selected Study Date (ISO yyyy-mm-dd). Starts on the primary / latest date. */
  studyDate: string;
  setStudyDate(iso: string): void;
  /** Primary / latest Study Date (ISO). */
  primaryDate: string;
  /** Scores, bands, tiles and Heat Zones for the selected Study Date. */
  observation: Observation;
  /** Observation for the primary Study Date. */
  primaryObservation: Observation;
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

export interface HeatBriefProviderProps {
  dates: StudyDateOption[];
  primaryDate: string;
  observations: Observation[];
  children: ReactNode;
}

export function HeatBriefProvider({ dates, primaryDate, observations, children }: HeatBriefProviderProps) {
  const [layer, setLayer] = useState<LayerKey>('severity');
  const [studyDate, setStudyDateState] = useState(primaryDate);
  const [selectedSiteId, setSelectedSiteId] = useState<string | null>(null);
  const apiRef = useRef<MapApi | null>(null);

  const primaryObservation = useMemo(
    () => observations.find((o) => o.study_date === primaryDate) ?? observations[observations.length - 1],
    [observations, primaryDate],
  );
  const observation = useMemo(
    () => observations.find((o) => o.study_date === studyDate) ?? primaryObservation,
    [observations, studyDate, primaryObservation],
  );

  const setStudyDate = useCallback(
    (iso: string) => {
      if (dates.some((d) => d.iso === iso)) setStudyDateState(iso);
    },
    [dates],
  );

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
    () => ({
      layer,
      setLayer,
      dates,
      studyDate,
      setStudyDate,
      primaryDate,
      observation,
      primaryObservation,
      selectedSiteId,
      registerMapApi,
      selectSiteFromMap,
      showSiteOnMap,
      showLayerOnMap,
    }),
    [
      layer,
      dates,
      studyDate,
      setStudyDate,
      primaryDate,
      observation,
      primaryObservation,
      selectedSiteId,
      registerMapApi,
      selectSiteFromMap,
      showSiteOnMap,
      showLayerOnMap,
    ],
  );

  return <UiContext.Provider value={value}>{children}</UiContext.Provider>;
}

export function useHeatBriefUi(): UiState {
  const ctx = useContext(UiContext);
  if (!ctx) throw new Error('useHeatBriefUi must be used inside HeatBriefProvider');
  return ctx;
}
