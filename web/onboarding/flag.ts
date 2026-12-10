// A yes/no kept on this device. Storage can be refused (a private tab, a strict setting), and then the answer is
// simply not remembered: the person is asked again next time.
export function readFlag(key: string): boolean {
  try {
    return window.localStorage.getItem(key) === "yes";
  } catch {
    return false;
  }
}

export function writeFlag(key: string) {
  try {
    window.localStorage.setItem(key, "yes");
  } catch {
    // Not remembered, see above.
  }
}
