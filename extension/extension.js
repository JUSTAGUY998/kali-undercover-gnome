import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Shell from 'gi://Shell';
import St from 'gi://St';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as ModalDialog from 'resource:///org/gnome/shell/ui/modalDialog.js';

import {buildTen} from './ten.js';

const colors = {windows10: '#151719', windows11: '#293549', backtrack: '#521824',
    halloween: '#492617', custom: '#214d64'};

function button(label, action) {
    const b = new St.Button({label, can_focus: true, style_class: 'evolution-button'});
    b.connect('clicked', action);
    return b;
}

export default class Evolution extends Extension {
    enable() {
        this.settings = this.getSettings();
        this.system = Shell.AppSystem.get_default();
        this.cleanups = [];
        this.bars = [];
        this.clocks = [];
        this.signals = [];
        for (const [object, signal] of [[this.settings, 'changed::profile'], 
             [this.settings, 'changed::custom-color'], [Main.layoutManager, 'monitors-changed'],
            [this.system, 'app-state-changed']]) {
            this.signals.push([object, object.connect(signal, () => this.render())]);
        }
        for (const profile of Object.keys(colors)) {
            for (const preference of ['height-', 'pins-']) {
                const id = this.settings.connect('changed::' + preference + profile, () => this.render());
                this.signals.push([this.settings, id]);
            }
        }
        this.render();
    }

    clearBars() {
        for (const clean of this.cleanups.splice(0)) clean();
        for (const bar of this.bars) {
            Main.layoutManager.removeChrome(bar);
            bar.destroy();
        }
        this.bars = [];
        this.clocks = [];
        if (this.timer) {
            GLib.Source.remove(this.timer);
            this.timer = 0;
        }
    }

    render() {
        this.clearBars();
        this.settings.reset('rendered');
        try {
            this.drawProfile();
        } catch (error) {
            this.clearBars();
            console.error(error);
        }
    }

    drawProfile() {
        const profile = this.settings.get_string('profile');
        if (!Object.hasOwn(colors, profile)) {
            this.settings.reset('rendered');
            this.dialog?.close();
            return;
        }
        const h = this.settings.get_int('height-' + profile);
        const custom = this.settings.get_string('custom-color');
        const color = profile === 'custom' && /^#[a-f0-9]{6}$/i.test(custom) ? custom : colors[profile];
        if (profile === 'windows10') {
            const panel = Main.layoutManager.panelBox;
            const visible = panel.visible;
            const quick = Main.panel.statusArea.quickSettings?.menu;
            const sync = () => { panel.visible = visible && (Main.overview.visible || Boolean(quick?.isOpen)); };
            const signals = [[Main.overview,Main.overview.connect('showing',()=>{panel.visible=visible;})],
                [Main.overview,Main.overview.connect('hidden',sync)]];
            if (quick) signals.push([quick,quick.connect('open-state-changed',sync)]);
            sync();
            this.cleanups.push(() => {
                for (const [obj,id] of signals) obj.disconnect(id);
                panel.visible=visible;
            });
        }
        const backgrounds = Main.layoutManager._backgroundGroup;
        if (!backgrounds || backgrounds.get_parent() !== global.window_group)
            throw new Error('Unsupported GNOME background layout');
        let art = this.dir.get_child('assets').get_child(profile + '.svg');
        if (profile === 'windows10') {
            const kaliArt = Gio.File.new_for_path('/usr/share/kali-undercover/backgrounds/Windows-10.jpg');
            if (kaliArt.query_exists(null)) art = kaliArt;
        }
        if (profile === 'windows10' || profile === 'windows11') {
            const userArt = Gio.File.new_for_path(GLib.build_filenamev([
                GLib.get_user_data_dir(), 'kali-undercover-evolution-wallpapers', profile + '.png']));
            if (userArt.query_exists(null)) art = userArt;
        }
        if (!art.query_exists(null)) throw new Error('Missing skin artwork');
        for (const m of Main.layoutManager.monitors) {
            const backdrop = new St.Widget({reactive: false, can_focus: false});
            const uri = art.get_uri().replaceAll("'", "%27");
            backdrop.set_style("background-image: url('" + uri + "'); background-size: cover;");
            backdrop.set_position(m.x, m.y);
            backdrop.set_size(m.width, m.height);
            global.window_group.insert_child_above(backdrop, backgrounds);
            this.cleanups.push(() => backdrop.destroy());
            const bar = new St.BoxLayout({style_class: profile==='windows10'?'ten-bar':'evolution-bar',
                style: 'background-color: ' + color + ';'});
            this.bars.push(bar);
            Main.layoutManager.addChrome(bar, {affectsStruts: true, trackFullscreen: true});
            bar.set_position(m.x, m.y + m.height - h);
            bar.set_size(m.width, h);
            if (profile === 'windows10') {
                buildTen(this,bar,m,this.clocks,this.cleanups);
                continue;
            }
            const group = new St.BoxLayout({x_expand: true,
                x_align: profile === 'windows11' ? Clutter.ActorAlign.CENTER : Clutter.ActorAlign.START});
            bar.add_child(group);
            group.add_child(button('Start', () => this.menu()));
            const running = this.system.get_running();
            const ids = new Set([...this.settings.get_strv('pins-' + profile), ...running.map(a => a.get_id())]);
            const capacity = Math.max(0, Math.floor((m.width - 280) / 52));
            for (const id of [...ids].slice(0, capacity)) {
                const app = this.system.lookup_app(id);
                if (!app) continue;
                const b = new St.Button({child: app.create_icon_texture(22), accessible_name: app.get_name(),
                    can_focus: true, style_class: running.includes(app) ? 'evolution-running' : 'evolution-button'});
                b.connect('clicked', () => app.activate());
                group.add_child(b);
            }
            bar.add_child(button('System', () => Main.panel.statusArea.quickSettings?.menu.toggle()));
            const clock = new St.Label({y_align: Clutter.ActorAlign.CENTER});
            bar.add_child(clock);
            this.clocks.push(clock);
        }
        const tick = () => {
            const time = GLib.DateTime.new_now_local().format(profile==='windows10'?'%H:%M%n%d/%m/%Y':'%H:%M');
            for (const c of this.clocks) c.text = time;
            return GLib.SOURCE_CONTINUE;
        };
        tick();
        if (this.bars.length) this.settings.set_string('rendered', profile);
        this.timer = GLib.timeout_add_seconds(GLib.PRIORITY_DEFAULT, 5, tick);
    }

    menu() {
        if (this.dialog) return;
        const profile = this.settings.get_string('profile');
        const dialog = new ModalDialog.ModalDialog({});
        this.dialog = dialog;
        dialog.connect('destroy', () => { this.dialog = null; });
        const content = dialog.contentLayout;
        content.add_style_class_name('evolution-menu-' + profile);
        const search = new St.Entry({hint_text: 'Search installed applications', can_focus: true});
        content.add_child(search);
        const apps = this.system.get_installed().filter(info => info.should_show())
            .map(info => this.system.lookup_app(info.get_id())).filter(Boolean)
            .sort((a,b) => a.get_name().localeCompare(b.get_name()));
        const filters = new St.BoxLayout({});
        content.add_child(filters);
        const list = new St.BoxLayout({vertical: true});
        const scroll = new St.ScrollView({style: 'height: 300px; min-width: 320px;'});
        scroll.set_child(list);
        content.add_child(scroll);
        let category = 'All';
        const update = () => {
            list.destroy_all_children();
            const pins = this.settings.get_strv('pins-' + profile);
            const recent = Shell.AppUsage.get_default().get_most_used().slice(0, 12);
            for (const app of apps) {
                const categories = (app.get_app_info()?.get_categories() ?? '').split(';');
                if (category === 'Pinned' && !pins.includes(app.get_id())) continue;
                if (category === 'Frequent' && !recent.some(a => a.get_id() === app.get_id())) continue;
                if (!['All','Pinned','Frequent'].includes(category) && !categories.includes(category)) continue;
                if (!app.get_name().toLowerCase().includes(search.get_text().toLowerCase())) continue;
                const row = new St.BoxLayout({});
                const launch = button(app.get_name(), () => { dialog.close(); app.activate(); });
                launch.x_expand = true;
                row.add_child(launch);
                const pinned = pins.includes(app.get_id());
                row.add_child(button(pinned ? 'Unpin' : 'Pin', () => {
                    this.settings.set_strv('pins-' + profile, pinned ? pins.filter(p => p !== app.get_id()) : [...pins,app.get_id()]);
                    update();
                }));
                list.add_child(row);
            }
            if (!list.get_n_children()) list.add_child(new St.Label({text: 'No matching applications'}));
        };
        for (const label of ['All','Pinned','Frequent','Utility','Development']) {
            filters.add_child(button(label, () => { category = label; update(); }));
        }
        search.clutter_text.connect('text-changed', update);
        dialog.setButtons([{label:'Close', key:Clutter.KEY_Escape, action:() => dialog.close()}]);
        update();
        dialog.setInitialKeyFocus(search.clutter_text);
        if (!dialog.open()) dialog.destroy();
    }

    disable() {
        for (const [obj, id] of this.signals) obj.disconnect(id);
        this.dialog?.destroy();
        this.clearBars();
        this.settings.reset('rendered');
        this.settings = null;
        this.system = null;
    }
}
