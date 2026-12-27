type ReactHost = typeof import('react');

const React = (globalThis as typeof globalThis & { React: ReactHost }).React;

export default React;
export const useEffect = React.useEffect;
export const useMemo = React.useMemo;
export const useRef = React.useRef;
export const useState = React.useState;
