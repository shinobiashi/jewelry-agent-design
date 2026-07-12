import type { DetailedHTMLProps, HTMLAttributes } from 'react'

type ModelViewerAttributes = DetailedHTMLProps<HTMLAttributes<HTMLElement>, HTMLElement> & {
  src?: string
  alt?: string
  poster?: string
  'camera-controls'?: boolean
  'auto-rotate'?: boolean
  'camera-orbit'?: string
  'shadow-intensity'?: string | number
  'environment-image'?: string
  exposure?: string | number
  ar?: boolean
}

declare module 'react' {
  namespace JSX {
    interface IntrinsicElements {
      'model-viewer': ModelViewerAttributes
    }
  }
}

export {}
