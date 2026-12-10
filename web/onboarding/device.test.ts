import { describe, expect, it } from "vitest";
import { deviceOf, isIphone } from "./device";

const IPHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 Version/18.0 Mobile/15E148 Safari/604.1";
const IPAD = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 Version/18.0 Safari/605.1.15";
const ANDROID = "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 Chrome/128.0 Mobile Safari/537.36";
const IPHONE_CHROME = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) CriOS/128.0 Mobile/15E148 Safari/604.1";
const WINDOWS_CHROME = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/128.0 Safari/537.36";
const FACEBOOK = `${IPHONE} [FBAN/FBIOS;FBAV/450.0]`;
const INSTAGRAM = `${IPHONE} Instagram 300.0`;
const MESSENGER = `${IPHONE} [FBAN/MessengerForiOS;FBAV/450.0]`;
const TIKTOK = `${ANDROID} musical_ly_2023 BytedanceWebview/d8a21c6`;
const SNAPCHAT = `${IPHONE} Snapchat/12.0`;
const LINE = `${ANDROID} Line/13.0`;
const ZALO = `${ANDROID} Zalo android/12345`;

describe("deviceOf", () => {
  it("is installed once opened from the Home Screen, whatever the phone", () => {
    expect(deviceOf(IPHONE, true, 5)).toBe("installed");
    expect(deviceOf(ZALO, true, 5)).toBe("installed");
    expect(deviceOf(WINDOWS_CHROME, true, 0)).toBe("installed");
  });

  it("is inApp inside the chat and social apps' own browsers", () => {
    for (const userAgent of [FACEBOOK, INSTAGRAM, MESSENGER, TIKTOK, SNAPCHAT, LINE, ZALO]) {
      expect(deviceOf(userAgent, false, 5)).toBe("inApp");
    }
  });

  it("is iphone in Safari on an iPhone, and on an iPad, which calls itself a Mac", () => {
    expect(deviceOf(IPHONE, false, 5)).toBe("iphone");
    expect(deviceOf(IPAD, false, 5)).toBe("iphone");
  });

  it("is iphoneChrome in Chrome on an iPhone", () => {
    expect(deviceOf(IPHONE_CHROME, false, 5)).toBe("iphoneChrome");
  });

  it("is android on Android", () => {
    expect(deviceOf(ANDROID, false, 5)).toBe("android");
  });

  it("is computer for a real Mac, which has no touch screen, and for Windows", () => {
    expect(deviceOf(IPAD, false, 0)).toBe("computer");
    expect(deviceOf(WINDOWS_CHROME, false, 0)).toBe("computer");
  });
});

describe("isIphone", () => {
  it("is true for an iPhone and an iPad, false for Android and a Mac", () => {
    expect(isIphone(IPHONE, 5)).toBe(true);
    expect(isIphone(IPAD, 5)).toBe(true);
    expect(isIphone(ANDROID, 5)).toBe(false);
    expect(isIphone(IPAD, 0)).toBe(false);
  });
});
