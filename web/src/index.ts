import leftPad from "left-pad";
import ms from "ms";

export function timeoutMs(text: string): number {
  return ms(text);
}

export function timeoutLabel(text: string): string {
  return leftPad(String(timeoutMs(text)), 8);
}
