import type { ButtonHTMLAttributes } from 'react';
// Small shadcn-style button.
export function Button({ className = '', ...props }: ButtonHTMLAttributes<HTMLButtonElement>) {
  return <button className={`rounded-md bg-ink px-4 py-2 font-medium text-white hover:opacity-90 focus-visible:outline-2 focus-visible:outline-water disabled:opacity-50 ${className}`} {...props} />;
}
