import json
import gi
gi.require_version('Gtk','3.0')
from gi.repository import Gtk, GdkPixbuf
from desktop import WINDOWS, import_wallpaper, wallpaper_file, PROFILES, audit, plan, require_session


def show(engine):
    ok, _ = Gtk.init_check(None)
    if not ok:
        raise ValueError('Open the dashboard in a graphical session.')
    Gtk.Settings.get_default().set_property('gtk-application-prefer-dark-theme', True)
    window = Gtk.Window(title='Kali Undercover Evolution')
    window.set_default_size(740, 670)
    window.connect('destroy', Gtk.main_quit)
    scroll = Gtk.ScrolledWindow()
    window.add(scroll)
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin=24)
    scroll.add(box)
    info = audit()
    title = Gtk.Label(xalign=0)
    title.set_markup('<span size="x-large" weight="bold">Desktop profiles</span>')
    box.add(title)
    box.add(Gtk.Label(label=' · '.join(filter(None,[info['os'],info['shell'],info['session']])),xalign=0))
    status = Gtk.Label(xalign=0)
    box.add(status)
    picker = Gtk.ComboBoxText()
    for name,label in zip(PROFILES,['Windows 10','Windows 11','BackTrack','Halloween','Custom']):
        picker.append(name,label)
    picker.set_active(0)
    box.add(picker)
    desktop_icons = Gtk.CheckButton(label='Temporarily use Windows icons for desktop items and folders')
    box.add(desktop_icons)
    preview = Gtk.Image()
    box.add(preview)
    details = Gtk.Label(xalign=0, wrap=True, selectable=True)
    box.add(details)
    row = Gtk.Box(spacing=8)
    box.add(row)

    def refresh(*_):
        name = picker.get_active_id()
        desktop_icons.set_sensitive(name in WINDOWS)
        preview.set_from_pixbuf(GdkPixbuf.Pixbuf.new_from_file_at_scale(str(wallpaper_file(name)),560,200,True))
        current = engine.active()
        status.set_text(f"Current profile: {current['profile']} · Snapshot: {current['status']}" if current else 'Original desktop · No pending restoration')
        details.set_text('Activating draws a temporary backdrop, taskbar and launcher. The optional desktop icons checkbox also changes your GNOME icon theme until restoration. The supplied extension must already be active. Your terminal, login screen, network and personal files are outside these settings. No session restart is requested.')

    def message(text, question=False, options=None):
        d = Gtk.MessageDialog(transient_for=window, modal=True,
                              message_type=Gtk.MessageType.QUESTION if question else Gtk.MessageType.INFO,
                              buttons=Gtk.ButtonsType.NONE,text=text)
        for idx, label in enumerate(options or ['Close'],1):
            d.add_button(label,idx)
        result=d.run()
        d.destroy()
        return result

    def activate():
        name=picker.get_active_id()
        require_session(info)
        values=plan(name, name in WINDOWS and desktop_icons.get_active())
        if message('Activate this profile?\n\n'+'\n'.join(f'{k}: {v}' for k,v in values.items()),True,['Cancel','Activate'])==2:
            engine.activate(name,values,{k:info[k] for k in ('shell','session')}, engine.backend.verify_render)

    def restore(repair=False):
        conflicts=(engine.recover if repair else engine.restore)()
        if conflicts:
            choice=message('These settings changed since activation:\n'+json.dumps(conflicts,indent=2),True,
                           ['Decide later','Keep newer values','Restore originals'])
            if choice in (2,3):
                engine.restore('keep' if choice==2 else 'original')

    def select_wallpaper():
        profile = picker.get_active_id()
        if profile not in WINDOWS:
            raise ValueError('Choose a Windows profile first.')
        chooser = Gtk.FileChooserDialog(title='Select the default wallpaper from your Windows installation',
                                        transient_for=window, action=Gtk.FileChooserAction.OPEN)
        chooser.add_button('Cancel', Gtk.ResponseType.CANCEL)
        chooser.add_button('Use wallpaper', Gtk.ResponseType.OK)
        try:
            if chooser.run() == Gtk.ResponseType.OK:
                import_wallpaper(profile, chooser.get_filename())
        finally:
            chooser.destroy()

    def preferences():
        settings,_ = engine.backend.setting('profile')
        d = Gtk.Dialog(title='Taskbar settings',transient_for=window,modal=True)
        area=d.get_content_area()
        area.add(Gtk.Label(label='Taskbar height in logical pixels'))
        size=Gtk.SpinButton.new_with_range(34,72,1)
        size.set_value(settings.get_int('height-'+picker.get_active_id()))
        area.add(size)
        area.add(Gtk.Label(label='Custom profile color'))
        from gi.repository import Gdk
        color=Gdk.RGBA()
        color.parse(settings.get_string('custom-color'))
        swatch=Gtk.ColorButton.new_with_rgba(color)
        area.add(swatch)
        d.add_button('Cancel',0)
        d.add_button('Save',1)
        d.show_all()
        if d.run()==1:
            c=swatch.get_rgba()
            settings.set_int('height-'+picker.get_active_id(),size.get_value_as_int())
            settings.set_string('custom-color','#%02x%02x%02x'%tuple(round(x*255) for x in (c.red,c.green,c.blue)))
        d.destroy()

    def bind(container, label, fn):
        b=Gtk.Button(label=label)
        def run(*_):
            try:
                fn()
                refresh()
            except Exception as exc:
                message(str(exc))
        b.connect('clicked',run)
        container.add(b)
        return b

    bind(row,'Activate',activate).get_style_context().add_class('suggested-action')
    bind(row,'Restore Original',restore)
    bind(row,'Recover',lambda:restore(True))
    extra=Gtk.Box(spacing=8)
    box.add(extra)
    bind(extra,'Snapshots',lambda:message('\n'.join(f"{j['time']} · {j['profile']} · {j['status']}" for j in engine.history()) or 'No snapshots yet.'))
    bind(extra,'Diagnostics',lambda:message(json.dumps(info,indent=2)))
    bind(extra,'Settings',preferences)
    bind(extra,'Choose wallpaper',select_wallpaper)
    bind(extra,'Verify assets',lambda:message('\n'.join(f"{p}: {wallpaper_file(p)}" for p in PROFILES)))
    picker.connect('changed',refresh)
    refresh()
    window.show_all()
    Gtk.main()
