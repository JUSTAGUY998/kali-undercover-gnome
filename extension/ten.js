import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import St from 'gi://St';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';

function action(child, label, callback, style = 'ten-key') {
    const widget = new St.Button({child, accessible_name: label, can_focus: true, style_class: style});
    widget.connect('clicked', callback);
    return widget;
}

function icon(name, size) {
    return new St.Icon({icon_name: name, icon_size: size});
}

export function buildTen(extension, bar, monitor, clocks, cleanups) {
    const system = extension.system;
    const settings = extension.settings;
    const artwork = extension.dir.get_child('assets').get_child('Evolution-Ten').get_child('scalable');
    function appIcon(app, size) {
        const native = app.get_app_info()?.get_icon();
        const names = [app.get_id().replace(/\.desktop$/, ''), ...(native?.get_names?.() ?? [])];
        for (const name of names) {
            if (!/^[a-z0-9._-]+$/i.test(name)) continue;
            const file = artwork.get_child(name + '.svg');
            if (file.query_exists(null))
                return new St.Icon({gicon: new Gio.FileIcon({file}), icon_size: size});
        }
        return app.create_icon_texture(size);
    }
    const row = new St.BoxLayout({x_expand: true});
    bar.add_child(row);
    const pane = new St.Icon({gicon: new Gio.FileIcon({file:extension.dir.get_child('art').get_child('start.svg')}), icon_size:20});
    const start = action(pane, 'Start', () => menu.toggle());
    row.add_child(start);
    const menu = new PopupMenu.PopupMenu(start, 0, St.Side.BOTTOM);
    Main.uiGroup.add_child(menu.actor);
    menu.actor.add_style_class_name('ten-menu');
    menu.actor.hide();
    const manager = new PopupMenu.PopupMenuManager(start);
    manager.addMenu(menu);
    cleanups.push(() => {manager.removeMenu(menu); menu.destroy();});
    const section = new PopupMenu.PopupMenuSection();
    menu.addMenuItem(section);
    const search = new St.Entry({hint_text:'Search apps', can_focus:true, style_class:'ten-entry'});
    section.box.add_child(search);
    const body = new St.BoxLayout({style_class:'ten-body'});
    section.box.add_child(body);
    if (monitor.width >= 600) {
        const rail = new St.BoxLayout({vertical:true, style_class:'ten-rail'});
        body.add_child(rail);
        rail.add_child(action(icon('view-list-symbolic',16),'All apps',()=>{search.set_text('');search.grab_key_focus();}));
        rail.add_child(new St.Widget({y_expand:true}));
        for (const [id,label,glyph] of [
            ['org.gnome.Nautilus.desktop','Files','folder-symbolic'],
            ['org.gnome.Settings.desktop','Settings','preferences-system-symbolic'],
        ]) {
            const app = system.lookup_app(id);
            if (app) rail.add_child(action(icon(glyph,17),label,()=>launch(app)));
        }
    }
    const height = Math.min(360, Math.max(120, monitor.height - 180));
    const scroll = new St.ScrollView({style:'height: '+height+'px; width: 220px;'});
    body.add_child(scroll);
    const list = new St.BoxLayout({vertical:true});
    scroll.set_child(list);
    const tiles = new St.BoxLayout({vertical:true, style_class:'ten-tiles'});
    if (monitor.width >= 540) body.add_child(tiles);
    else cleanups.push(() => tiles.destroy());
    const apps = system.get_installed().filter(info => info.should_show())
        .map(info => system.lookup_app(info.get_id())).filter(Boolean)
        .sort((a,b) => a.get_name().localeCompare(b.get_name()));
    const favoriteIds = new Gio.Settings({schema_id:'org.gnome.shell'}).get_strv('favorite-apps');
    const pins = settings.get_strv('pins-windows10');
    const favorites = favoriteIds.map(id => system.lookup_app(id)).filter(Boolean);
    function launch(app) {menu.close(); app.activate();}
    function populate() {
        const query = search.get_text().trim().toLowerCase();
        list.destroy_all_children();
        let initial = '';
        for (const app of apps.filter(a => a.get_name().toLowerCase().includes(query))) {
            const name = app.get_name();
            if (initial !== name[0].toUpperCase()) {
                initial = name[0].toUpperCase();
                list.add_child(new St.Label({text:initial,style_class:'ten-letter'}));
            }
            const line = new St.BoxLayout({});
            const item = new St.BoxLayout({style_class:'ten-app'});
            item.add_child(appIcon(app,22));
            item.add_child(new St.Label({text:name,y_align:Clutter.ActorAlign.CENTER}));
            const open = action(item,name,()=>launch(app),'ten-list-button');
            open.x_expand = true;
            open.x_align = Clutter.ActorAlign.START;
            line.add_child(open);
            const id = app.get_id();
            const pinned = pins.includes(id);
            line.add_child(action(icon(pinned?'starred-symbolic':'non-starred-symbolic',12),pinned?'Unpin':'Pin',()=>{
                settings.set_strv('pins-windows10',pinned?pins.filter(p=>p!==id):[...pins,id]);
            },'ten-pin'));
            list.add_child(line);
        }
        if (!list.get_n_children()) list.add_child(new St.Label({text:'No matching apps'}));
    }
    const pinnedApps = pins.map(id=>system.lookup_app(id)).filter(Boolean);
    const featured = pinnedApps.length ? pinnedApps : favorites;
    tiles.add_child(new St.Label({text:pinnedApps.length?'Pinned':'Favorites',style_class:'ten-letter'}));
    let tileRow;
    for (const [i,app] of featured.slice(0,6).entries()) {
        if (i%2===0) {tileRow=new St.BoxLayout({style_class:'ten-tile-row'});tiles.add_child(tileRow);}
        const contents=new St.BoxLayout({vertical:true,style_class:'ten-tile-inner'});
        contents.add_child(appIcon(app,30));
        contents.add_child(new St.Label({text:app.get_name()}));
        tileRow.add_child(action(contents,app.get_name(),()=>launch(app),'ten-tile'));
    }
    search.clutter_text.connect('text-changed',populate);
    menu.connect('open-state-changed',(_menu,open)=>{
        if (open) {search.set_text('');populate();search.grab_key_focus();}
    });
    const find = new St.BoxLayout({style_class:'ten-find-inner'});
    find.add_child(icon('system-search-symbolic',17));
    if (monitor.width>=720) find.add_child(new St.Label({text:'Type here to search',y_align:Clutter.ActorAlign.CENTER}));
    row.add_child(action(find,'Search apps',()=>{menu.open();search.grab_key_focus();},'ten-find'));
    if (monitor.width >= 720)
        row.add_child(action(icon('view-grid-symbolic', 17), 'Task View', () => Main.overview.toggle()));
    const running = system.get_running();
    const taskIds = [...new Set([...pins,...favoriteIds,...running.map(a=>a.get_id())])];
    for (const id of taskIds.slice(0,Math.max(0,Math.floor((monitor.width-450)/48)))) {
        const app = system.lookup_app(id);
        if (app) row.add_child(action(appIcon(app,23),app.get_name(),()=>app.activate(),
            running.includes(app)?'ten-key ten-running':'ten-key'));
    }
    row.add_child(new St.Widget({x_expand:true}));
    const qs = Main.panel.statusArea.quickSettings;
    if (qs) row.add_child(action(icon('preferences-system-symbolic',16),'Quick Settings',()=>{
        Main.layoutManager.panelBox.show();qs.menu.toggle();
    }));
    const clock = new St.Label({style_class:'ten-clock',y_align:Clutter.ActorAlign.CENTER});
    row.add_child(clock);
    clocks.push(clock);
}
