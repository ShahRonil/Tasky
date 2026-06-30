export interface TaskyDesktopAPI {
  isDesktop: boolean;
  onOpenVoice: (callback: () => void) => () => void;
}

declare global {
  interface Window {
    tasky?: TaskyDesktopAPI;
  }
}

export {};
