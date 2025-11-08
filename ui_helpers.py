# ui_helpers.py
# Helper functions for Tkinter UI styling

def hex_to_rgb(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i+2], 16)/255.0 for i in (0, 2, 4))

def rgb_to_hex(r,g,b):
    return '#%02x%02x%02x' % (int(r*255), int(g*255), int(b*255))

def lighten_color(hexc, amount=0.1):
    try:
        r,g,b = hex_to_rgb(hexc)
        r = min(r + amount, 1.0); g = min(g + amount, 1.0); b = min(b + amount, 1.0)
        return rgb_to_hex(r,g,b)
    except:
        return hexc

def darken_color(hexc, amount=0.1):
    try:
        r,g,b = hex_to_rgb(hexc)
        r = max(r - amount, 0.0); g = max(g - amount, 0.0); b = max(b - amount, 0.0)
        return rgb_to_hex(r,g,b)
    except:
        return hexc

def add_hover_effect(widget):
    def on_enter(e):
        try:
            widget._orig_bg = widget['bg']
            widget['bg'] = lighten_color(widget['bg'], 0.06)
        except: pass
    def on_leave(e):
        try:
            widget['bg'] = getattr(widget, '_orig_bg', widget['bg'])
        except: pass
    widget.bind("<Enter>", on_enter)
    widget.bind("<Leave>", on_leave)