import { createContext, type ReactNode, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { mastersApi } from '../api/services';
import type { Client, LegalEntity, Lookup, Unit } from '../types';
import { useAuth } from './AuthContext';

interface MastersState {
  orgTree: Client[];
  lookups: Lookup[];
  loaded: boolean;
  reload: () => Promise<void>;
  options: (category: string) => Lookup[];
  label: (category: string, code: string | null | undefined) => string;
  client: (id: number | null | undefined) => Client | undefined;
  legalEntity: (id: number | null | undefined) => LegalEntity | undefined;
  unit: (id: number | null | undefined) => Unit | undefined;
  allUnits: Unit[];
}

const MastersContext = createContext<MastersState | null>(null);

export function MastersProvider({ children }: { children: ReactNode }) {
  const { user } = useAuth();
  const [orgTree, setOrgTree] = useState<Client[]>([]);
  const [lookups, setLookups] = useState<Lookup[]>([]);
  const [loaded, setLoaded] = useState(false);

  const reload = useCallback(async () => {
    const [tree, lk] = await Promise.all([mastersApi.orgTree(), mastersApi.lookups()]);
    setOrgTree(tree);
    setLookups(lk);
    setLoaded(true);
  }, []);

  useEffect(() => {
    if (user) void reload().catch(() => setLoaded(true));
    else {
      setOrgTree([]);
      setLookups([]);
      setLoaded(false);
    }
  }, [user, reload]);

  const value = useMemo<MastersState>(() => {
    const les = orgTree.flatMap((c) => c.legal_entities);
    const units = les.flatMap((l) => l.units);
    return {
      orgTree, lookups, loaded, reload,
      options: (category) => lookups.filter((l) => l.category === category),
      label: (category, code) =>
        code ? (lookups.find((l) => l.category === category && l.code === code)?.label ?? code) : '—',
      client: (id) => orgTree.find((c) => c.id === id),
      legalEntity: (id) => les.find((l) => l.id === id),
      unit: (id) => units.find((u) => u.id === id),
      allUnits: units,
    };
  }, [orgTree, lookups, loaded, reload]);

  return <MastersContext.Provider value={value}>{children}</MastersContext.Provider>;
}

export function useMasters(): MastersState {
  const ctx = useContext(MastersContext);
  if (!ctx) throw new Error('useMasters must be used inside MastersProvider');
  return ctx;
}
