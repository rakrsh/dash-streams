type ReactHost = typeof import('react');

const React = (globalThis as typeof globalThis & { React: ReactHost }).React;

export const Fragment = React.Fragment;

export function jsx(
  type: Parameters<ReactHost['createElement']>[0],
  props: Parameters<ReactHost['createElement']>[1],
  key?: string
) {
  return React.createElement(type, key === undefined ? props : { ...props, key });
}

export const jsxs = jsx;
