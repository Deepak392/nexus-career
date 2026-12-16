import { useEffect, useState } from "react";
import { ApiError, getApiErrorMessage } from "../services/auth";
import type { ApiPage } from "../services/pagination";

type LoadPage<T extends ApiPage<unknown>> = (page: number) => Promise<T>;

export function usePagedRequest<T extends ApiPage<unknown>>(load: LoadPage<T> | null, ownerId?: number) {
  const [page, setPage] = useState(1);
  const [revision, setRevision] = useState(0);
  const [result, setResult] = useState<{
    load: LoadPage<T>;
    ownerId?: number;
    page: number;
    revision: number;
    data?: T;
    error?: string;
  }>();

  useEffect(() => {
    if (!load) return;
    let active = true;
    load(page).then((data) => {
      if (active) setResult({ load, ownerId, page, revision, data });
    }).catch((error: unknown) => {
      if (!active) return;
      if (page > 1 && error instanceof ApiError && error.status === 404) {
        setPage(1);
      } else {
        setResult({ load, ownerId, page, revision, error: getApiErrorMessage(error) });
      }
    });
    return () => { active = false; };
  }, [load, ownerId, page, revision]);

  const current = result?.load === load && result.ownerId === ownerId && result.page === page && result.revision === revision ? result : undefined;
  return {
    page,
    data: current?.data,
    error: current?.error ?? "",
    loading: Boolean(load) && !current,
    setPage,
    reload: () => setRevision((value) => value + 1),
  };
}
