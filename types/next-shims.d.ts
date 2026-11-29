// Shims for Next.js internal type resolutions
declare module 'next' {
  export type Metadata = {
    title?: string | { default: string; template?: string };
    description?: string;
    keywords?: string[];
    authors?: Array<{ name: string; url?: string }>;
    openGraph?: Record<string, any>;
    twitter?: Record<string, any>;
    icons?: Record<string, any>;
  };
  export type NextConfig = Record<string, any>;
}

declare module 'next/image' {
  import React from 'react';
  const Image: React.FC<any>;
  export default Image;
}

declare module 'next/link' {
  import React from 'react';
  const Link: React.FC<any>;
  export default Link;
}

declare module 'next/font/google' {
  export function Geist(options?: any): { variable: string; className: string };
  export function Geist_Mono(options?: any): { variable: string; className: string };
  export function Inter(options?: any): { variable: string; className: string };
}

declare module 'next/navigation' {
  export function useRouter(): any;
  export function usePathname(): string;
  export function useSearchParams(): any;
  export function useParams(): Record<string, string | string[]>;
  export function redirect(url: string, type?: any): never;
  export function notFound(): never;
}

declare module 'next/server' {
  export class NextResponse<Body = any> extends Response {
    static json<T = any>(body: T, init?: ResponseInit): NextResponse<T>;
    static redirect(url: string | URL, init?: number | ResponseInit): NextResponse;
    static rewrite(destination: string | URL, init?: ResponseInit): NextResponse;
    static next(init?: ResponseInit): NextResponse;
  }
  export class NextRequest extends Request {
    nextUrl: URL;
    cookies: any;
    ip?: string;
    geo?: any;
  }
}

declare module 'next/server.js' {
  export * from 'next/server';
}

declare module 'next/types.js' {
  export type ResolvingMetadata = any;
  export type ResolvingViewport = any;
  export type AppProps = any;
  export default function defaultExport(...args: any[]): any;
}

declare module 'next/dist/lib/metadata/types/metadata-interface.js' {
  export type ResolvingMetadata = any;
  export type ResolvingViewport = any;
}

declare module 'next/dist/build/segment-config/app/app-segment-config.js' {
  export type InstantConfigForTypeCheckInternal = any;
  export type Prefetch = any;
  export type EnsureStatic = any;
}

declare module 'next/dist/*';
