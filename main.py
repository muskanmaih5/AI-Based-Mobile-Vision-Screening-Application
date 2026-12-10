"""
main.py - start the application with:
    python main.py
"""
import platform
import tkinter as tk


def main():
    # On Windows, display scaling (125%/150%) can make pixel-to-mm wrong;
    # DPI awareness makes the window use real pixels.
    if platform.system() == "Windows":
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass

    import storage
    storage.ensure_dirs()

    root = tk.Tk()
    from ui.app import App
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
