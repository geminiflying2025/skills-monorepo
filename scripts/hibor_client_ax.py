"""Small macOS Accessibility adapter for the installed Hibor client."""

from __future__ import annotations

import ctypes as C
import subprocess
import time


class AccessibilityError(RuntimeError):
    pass


class Accessibility:
    def __init__(self):
        self.cf = C.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
        self.ax = C.CDLL("/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices")
        signatures = {
            "CFStringCreateWithCString": ([C.c_void_p, C.c_char_p, C.c_uint32], C.c_void_p),
            "CFStringGetLength": ([C.c_void_p], C.c_long),
            "CFStringGetCString": ([C.c_void_p, C.c_char_p, C.c_long, C.c_uint32], C.c_bool),
            "CFGetTypeID": ([C.c_void_p], C.c_ulong),
            "CFArrayGetCount": ([C.c_void_p], C.c_long),
            "CFArrayGetValueAtIndex": ([C.c_void_p, C.c_long], C.c_void_p),
            "CFBooleanGetValue": ([C.c_void_p], C.c_bool),
            "CFNumberGetValue": ([C.c_void_p, C.c_int, C.c_void_p], C.c_bool),
            "CFURLGetString": ([C.c_void_p], C.c_void_p),
            "CFRetain": ([C.c_void_p], C.c_void_p),
            "CFRelease": ([C.c_void_p], None),
        }
        for name, (args, result) in signatures.items():
            fn = getattr(self.cf, name)
            fn.argtypes, fn.restype = args, result
        for name in ("CFString", "CFArray", "CFBoolean", "CFNumber", "CFURL"):
            getattr(self.cf, name + "GetTypeID").restype = C.c_ulong
        self.ax.AXIsProcessTrusted.restype = C.c_bool
        self.ax.AXUIElementCreateApplication.argtypes = [C.c_int]
        self.ax.AXUIElementCreateApplication.restype = C.c_void_p
        self.ax.AXUIElementCopyAttributeValue.argtypes = [C.c_void_p, C.c_void_p, C.POINTER(C.c_void_p)]
        self.ax.AXUIElementCopyAttributeValue.restype = C.c_int
        self.ax.AXUIElementPerformAction.argtypes = [C.c_void_p, C.c_void_p]
        self.ax.AXUIElementPerformAction.restype = C.c_int
        self.ax.AXUIElementSetMessagingTimeout.argtypes = [C.c_void_p, C.c_float]
        self.names = {}
        if not self.ax.AXIsProcessTrusted():
            raise AccessibilityError("Accessibility permission required for the scheduled Python runtime")

    def name(self, text):
        if text not in self.names:
            self.names[text] = self.cf.CFStringCreateWithCString(None, text.encode(), 0x08000100)
        return self.names[text]

    def string(self, ref):
        buf = C.create_string_buffer(self.cf.CFStringGetLength(ref) * 4 + 1)
        if self.cf.CFStringGetCString(ref, buf, len(buf), 0x08000100):
            return buf.value.decode("utf-8")
        return ""

    def convert(self, ref):
        kind = self.cf.CFGetTypeID(ref)
        if kind == self.cf.CFStringGetTypeID():
            return self.string(ref)
        if kind == self.cf.CFBooleanGetTypeID():
            return self.cf.CFBooleanGetValue(ref)
        if kind == self.cf.CFNumberGetTypeID():
            number = C.c_longlong()
            self.cf.CFNumberGetValue(ref, 4, C.byref(number))
            return number.value
        if kind == self.cf.CFURLGetTypeID():
            return self.string(self.cf.CFURLGetString(ref))
        return None

    def application(self):
        for attempt in range(15):
            result = subprocess.run(
                ["pgrep", "-f", "^/Applications/慧博智能策略终端.app/Contents/MacOS/慧博智能策略终端"],
                text=True, capture_output=True, check=False,
            )
            if result.stdout.split():
                ref = self.ax.AXUIElementCreateApplication(int(result.stdout.split()[0]))
                self.ax.AXUIElementSetMessagingTimeout(ref, 3.0)
                return Node(self, ref)
            if attempt == 0:
                subprocess.run(["open", "-a", "/Applications/慧博智能策略终端.app"], check=True)
            time.sleep(1)
        raise AccessibilityError("Hibor client did not start within 15 seconds")


class Node:
    def __init__(self, api, ref):
        self.api, self.ref = api, ref

    def __del__(self):
        if self.ref:
            self.api.cf.CFRelease(self.ref)

    def copy(self, name):
        out = C.c_void_p()
        err = self.api.ax.AXUIElementCopyAttributeValue(self.ref, self.api.name(name), C.byref(out))
        return out.value if err == 0 else None

    def get(self, name, default=""):
        ref = self.copy(name)
        if not ref:
            return default
        try:
            value = self.api.convert(ref)
            return default if value is None else value
        finally:
            self.api.cf.CFRelease(ref)

    def nodes(self, name="AXChildren"):
        ref = self.copy(name)
        if not ref:
            return []
        try:
            if self.api.cf.CFGetTypeID(ref) != self.api.cf.CFArrayGetTypeID():
                return []
            return [Node(self.api, self.api.cf.CFRetain(self.api.cf.CFArrayGetValueAtIndex(ref, i)))
                    for i in range(self.api.cf.CFArrayGetCount(ref))]
        finally:
            self.api.cf.CFRelease(ref)

    @property
    def role(self):
        return self.get("AXRole")

    @property
    def label(self):
        return self.get("AXTitle") or self.get("AXDescription") or self.get("AXValue")

    def press(self):
        err = self.api.ax.AXUIElementPerformAction(self.ref, self.api.name("AXPress"))
        if err:
            raise AccessibilityError(f"Cannot press {self.role}: AX error {err}")

    def walk(self, prune=(), limit=15000):
        pending = [self]
        count = 0
        while pending:
            node = pending.pop()
            yield node
            count += 1
            if count > limit:
                raise AccessibilityError("Accessibility tree exceeded expected size")
            if node.role not in prune:
                pending.extend(reversed(node.nodes()))

    def find(self, role, label, prune=("AXTable",)):
        for node in self.walk(prune=prune):
            if node.role == role and node.label == label:
                return node
        return None

    def text(self):
        parts = []
        for node in self.walk(limit=1000):
            if node.role in ("AXStaticText", "AXLink", "AXTextField"):
                text = node.get("AXValue") or node.get("AXTitle") or node.get("AXDescription")
                if isinstance(text, str) and text and not text.startswith(("http", "javascript:")):
                    parts.append(text)
        return " ".join(dict.fromkeys(parts))
