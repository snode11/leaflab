export interface NavigationOptions {depth?:boolean;restore?:boolean;leaveDepth?:boolean}
export type Navigate = (path: string, options?:NavigationOptions) => void;

export interface Receipt {
  id: string;
  title: string;
  origin: 'live' | 'saved' | 'schematic';
  task: string;
  population: string;
  summary?: string;
  data: unknown;
  source?: unknown;
  exportLinks?: Array<{ label: string; href: string }>;
}

/** Source-bound UI context, not a new evidence record or live request. */
export interface WorkingObject {
  id: string;
  title: string;
  origin: 'live' | 'saved' | 'schematic';
  task: string;
  population: string;
  selection?: string;
  returnTo: string;
  source?: unknown;
}

export interface PageProps {
  route: string;
  query: URLSearchParams;
  navigate: Navigate;
  onReceipt: (receipt: Receipt) => void;
  completedFlowersJobId?: string;
  presentation?: boolean;
  tomatoLiveReturnPath?: string;
  teachingReturnPath?: string;
  adaptiveReturnPath?: string;
  /** Actual recorded UI caller, never a query-derived source identity. */
  depthReturnPath?: string;
  /** An incoming held position owns focus/scroll; selection mount effects must defer. */
  restoreFocus?: boolean;
  onWorkingObject?: (object: WorkingObject) => void;
}
