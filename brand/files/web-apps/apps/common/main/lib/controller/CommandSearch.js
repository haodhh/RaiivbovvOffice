/*
 * SPDX-FileCopyrightText: 2026 RaiivbovvOffice contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 *
 * Finds a command by its name and runs it: Alt+Q, or the button in the header. The list is read from the ribbon every time it opens, so it
 * holds exactly what this editor offers now, in the language of the user, with the tab where the command lives and its shortcut.
 * Marks above and under letters don't matter: "in dam" finds "In đậm".
 */
if (Common === undefined)
    var Common = {};
Common.UI = Common.UI || {};

Common.UI.CommandSearch = _.extend({
    textButton: 'Find a command',
    textPlaceholder: 'What do you want to do?',
    textNothing: 'No command has this name.',
    textRecent: 'Used recently',
    textDisabled: 'Not available here',
    textFile: 'File',
    // Other names people type: the name in the ribbon, "=", names with commas between them, ";"
    textSynonyms: 'Bold=strong,heavy;Bullets=list,dots;Highlight color=marker,highlighter;Breaks=page break,new page;Page number=numbering of pages;Header & Footer=top of page,bottom of page;Text Box=frame;Merge & Center=join cells,combine cells;Merge cells=join cells,combine cells;Unmerge cells=split cells;Wrap text=line break;Freeze panes=lock rows,keep the header;Encrypt=password,lock;Track changes=revisions,suggestions;Table of Contents=toc;Add slide=new slide;Start slideshow=present;Transitions=slide effects;Animation=effects;Save As=save a copy',

    init: function () {
        if (this.ready) return;
        this.ready = true;
        const me = this;

        $('head').append('<style>' +
            '#slot-btn-commands .btn {width: auto; padding: 0 8px; display: inline-flex; align-items: center; gap: 6px; white-space: nowrap; font-weight: normal;}' +
            '#slot-btn-commands svg {width: 16px; height: 16px; flex: none;}' +
            '@media (max-width: 1180px) {#slot-btn-commands .btn span {display: none;} #slot-btn-commands .btn {padding: 0 6px;}}' +
            '.command-search {position: absolute; z-index: 1055; width: 520px; max-width: calc(100vw - 24px); color: var(--text-normal); background: var(--background-normal);' +
                'border: 1px solid var(--border-divider); border-radius: 6px; box-shadow: 0 8px 28px rgba(0, 0, 0, .28); overflow: hidden; font-size: 13px;}' +
            '.command-search input {box-sizing: border-box; width: 100%; height: 40px; padding: 0 14px; font-size: 14px; color: inherit; background: none; border: 0; border-bottom: 1px solid var(--border-divider); outline: none;}' +
            '.command-search ul {max-height: 352px; margin: 0; padding: 4px; overflow-y: auto; list-style: none;}' +
            '.command-search li {display: flex; align-items: center; gap: 10px; min-height: 32px; padding: 4px 10px; border-radius: 4px; cursor: pointer; user-select: none;}' +
            '.command-search li.current {background: var(--highlight-button-hover);}' +
            '.command-search li.note, .command-search li.disabled {cursor: default;}' +
            '.command-search li.note {min-height: 24px;}' +
            '.command-search .name {flex: 1 1 auto; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;}' +
            '.command-search .where, .command-search .keys, .command-search .note {flex: none; max-width: 46%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: var(--text-secondary); font-size: 12px;}' +
            '.command-search .keys {padding: 1px 6px; border: 1px solid var(--border-divider); border-radius: 3px; font-size: 11px;}' +
            '.command-search li.disabled .name {opacity: .5;}' +
            '.command-search mark {padding: 0; font-weight: bold; color: inherit; background: none;}' +
            '</style>');

        const $slot = $('<div class="btn-slot" id="slot-btn-commands"><button type="button" class="btn btn-header" data-hint="0" data-hint-direction="bottom" data-hint-offset="big">' +
            '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" aria-hidden="true"><circle cx="6.5" cy="6.5" r="4"/><path d="M9.5 9.5 14 14M5 5.5h3M5 7.5h3"/></svg><span></span></button></div>');
        $slot.find('span').text(me.textButton);
        $slot.find('button').attr({'aria-label': me.textButton + ' (Alt+Q)', title: me.textButton + ' (Alt+Q)'}).on('click', function () { me.box ? me.hide() : me.show(); });
        $('#slot-btn-search').before($slot);

        // Not a shortcut of the editor: it has to work while a menu or a field of the ribbon has the focus, and Alt+Gr is no Alt
        document.addEventListener('keydown', function (e) {
            if (81 === e.keyCode && e.altKey && !e.ctrlKey && !e.metaKey && !e.shiftKey) {
                e.preventDefault();
                e.stopPropagation();
                me.box ? me.hide() : me.show();
            }
        }, true);
        Common.NotificationCenter.on('window:resize', function () { me.hide(); });
    },

    plain: function (text) {
        return text.normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/[đĐ]/g, 'd').toLowerCase().replace(/\s+/g, ' ').trim();
    },

    // What a button or a menu item says. The ribbon breaks long names into two lines, an item may have a second line with details
    say: function (el, between) {
        const walk = document.createTreeWalker(el, NodeFilter.SHOW_TEXT), parts = [];
        for (let node = walk.nextNode(); node; node = walk.nextNode()) {
            const text = node.nodeValue.replace(/[\s\u00a0]+/g, ' ').trim();
            text && parts.push(text);
        }
        return parts.join(between);
    },

    collect: function () {
        const me = this, found = [], known = {}, others = {};
        me.textSynonyms.split(';').forEach(function (line) {
            const at = line.indexOf('=');
            if (at > 0) others[me.plain(line.slice(0, at))] = ', ' + line.slice(at + 1).split(',').map(me.plain).join(' , ') + ' ,';
        });
        // A command that is in the ribbon twice carries the same identifier with another number
        const twins = {}, twin = function (root, name) {
            const id = root.id || root.parentElement.id || '';
            if (!id || /^asc-gen/.test(id)) return false;
            const key = id.replace(/-?\d+$/, '') + '\n' + name;
            if (twins[key]) return true;
            twins[key] = true;
            return false;
        };
        const add = function (command) {
            const keys = /^(.*\S)\s*\(((?:Ctrl|Alt|Shift|Meta|⌘|⌥|⇧|F\d)[^()]*)\)$/.exec(command.name);
            if (keys) {
                command.name = keys[1];
                command.keys = keys[2];
            }
            const id = command.name + '\n' + command.where;
            if (!command.name || known[id]) return;
            known[id] = true;
            command.id = id;
            command.text = me.plain(command.name);
            command.more = others[command.text] || '';
            command.all = me.plain(command.name + ' ' + command.where);
            found.push(command);
        };
        const hidden = function (el) { return 'none' === el.style.display || el.classList.contains('hidden') || el.classList.contains('hide'); };
        const items = function (menu, where, base) {
            $(menu).children('li').each(function () {
                const a = $(this).children('a')[0], sub = $(this).children('.dropdown-menu')[0];
                if (!a || hidden(this) || hidden(a)) return;
                const name = me.say(a, ' · ');
                if (sub) items(sub, where + ' › ' + name, base);
                else if (name) add(_.extend({}, base, {name: name, where: where, el: a, kind: 'item', disabled: base.disabled || $(this).hasClass('disabled') || $(a).hasClass('disabled')}));
            });
        };

        $('.toolbar .tabs li a[data-tab]').each(function () {
            const tab = this.dataset.tab, title = me.say(this, ' ');
            if (hidden(this.parentElement) || 'file' === tab) return;
            add({name: title, where: '', el: this, kind: 'tab'});
            $(('home' === tab ? '.toolbar .panel.static, ' : '') + '.toolbar .panel[data-tab="' + tab + '"], .toolbar .more-container[data-tab="' + tab + '"]').find('button, .combobox').each(function () {
                const $el = $(this), group = $el.closest('.btn-group, .combobox')[0];
                if ($el.closest('.slot-btn-more').length || group && group !== this && $(group).find('button')[0] !== this) return;
                if ($el.parents('.dropdown-menu').not('.more-container').length) return;
                const root = group || this, box = $el.is('.combobox');
                if (hidden(root) || $el.closest('.group').is('.hidden, .hide') || $el.closest('.btn-slot').is('.hidden')) return;
                const caption = $(root).find('.caption')[0], menu = $(root).children('.dropdown-menu')[0], split = $(root).hasClass('split');
                const name = caption && me.say(caption, ' ') || $(root).attr('aria-label') || $el.attr('aria-label') || $el.find('input').attr('aria-label') || '';
                if (!name || twin(root, name)) return;
                const base = {tab: tab, disabled: $(root).hasClass('disabled') || $el.hasClass('disabled') || $el.prop('disabled') || $el.find('input').prop('disabled') || false};
                add(_.extend({name: name, where: title, el: box ? $el.find('input')[0] || this : this, kind: box ? 'field' : menu && !split ? 'menu' : 'button'}, base));
                !box && menu && items(menu, title + ' › ' + name.replace(/\s*\([^()]*\)$/, ''), base);
            });
        });

        // The File menu is built when it is opened for the first time
        const program = window.DE || window.SSE || window.PE || window.PDFE, left = program && program.getController && program.getController('LeftMenu'), file = left && left.leftMenu && left.leftMenu.menuFile;
        if (file && file.mode && !file.rendered && Common.Controllers.LaunchController.isScriptLoaded()) file.render();
        $('.toolbar .tabs li a[data-tab="file"]').length && $('#file-menu-panel .panel-menu li').each(function () {
            const a = $(this).find('a')[0] || this, name = me.say(a, ' ');
            if (!hidden(this) && 'fm-btn-return' !== this.id && name) add({name: name, where: me.textFile, el: a, kind: 'file', disabled: $(this).hasClass('disabled')});
        });
        $('#box-document-title .btn-slot button, .toolbar .extra .btn-slot button, .left-menu button, #left-btn-search').each(function () {
            const name = $(this).attr('aria-label');
            if (name && !$(this).closest('#slot-btn-commands').length && !hidden(this) && !hidden(this.parentElement)) add({name: name, where: '', el: this, kind: 'button', disabled: $(this).hasClass('disabled') || this.disabled});
        });
        return found;
    },

    // Every word has to be there. The start of the name counts more than the start of a word, and that more than the middle of one
    search: function (query) {
        const words = this.plain(query).split(' ').filter(Boolean), whole = words.join(' ');
        if (!words.length) return [];
        return this.commands.map(function (command) {
            let points = 0;
            for (const word of words) {
                const at = command.text.indexOf(word), other = at < 0 && command.more.indexOf(' ' + word) >= 0;
                if (at < 0 && !other && command.all.indexOf(word) < 0) return null;
                points += other ? 4 : at < 0 ? 1 : 0 === at ? 6 : ' ' === command.text[at - 1] ? 5 : 2;
            }
            points = points / words.length + (command.text === whole || command.more.indexOf(', ' + whole + ' ,') >= 0 ? 6 : command.text.startsWith(whole) || command.more.indexOf(', ' + whole) >= 0 ? 4 : command.text.indexOf(whole) >= 0 ? 2 : 0);
            return {command: command, points: points - command.text.length / 200 - (command.disabled ? 8 : 0) - ('item' === command.kind ? .5 : 0)};
        }).filter(Boolean).sort(function (a, b) { return b.points - a.points; }).slice(0, 40).map(function (x) { return x.command; });
    },

    recent: function () {
        try { return JSON.parse(localStorage.getItem('commands-recent') || '[]'); } catch (e) { return []; }
    },

    show: function () {
        const me = this;
        if (me.box || Common.Utils.ModalWindow.isVisible()) return;
        Common.UI.HintManager && Common.UI.HintManager.clearHints();
        $(document).trigger('click'); // closes an open menu
        me.commands = me.collect();
        me.api = window.Asc && window.Asc.editor || window.editor;
        me.api && me.api.asc_enableKeyEvents(false);

        me.box = $('<div class="command-search" role="dialog"><input type="text" spellcheck="false" autocomplete="off" role="combobox" aria-expanded="true" aria-controls="command-search-list"><ul id="command-search-list" role="listbox"></ul></div>');
        me.input = me.box.find('input').attr({placeholder: me.textPlaceholder, 'aria-label': me.textButton});
        me.list = me.box.find('ul');
        $('body').append(me.box);
        const button = $('#slot-btn-commands')[0], at = button ? button.getBoundingClientRect() : {right: window.innerWidth, bottom: 40};
        me.box.css({top: Math.round(at.bottom + 6), left: Math.max(12, Math.round(Math.min(at.right, window.innerWidth - 12) - me.box.outerWidth()))});

        me.input.on('input', function () { me.fill(); }).on('keydown', function (e) {
            e.stopPropagation();
            if (Common.UI.Keys.ESC === e.keyCode) me.hide();
            else if (Common.UI.Keys.RETURN === e.keyCode) me.run(me.shown[me.current]);
            else if (Common.UI.Keys.DOWN === e.keyCode || Common.UI.Keys.UP === e.keyCode) me.move(Common.UI.Keys.DOWN === e.keyCode ? 1 : -1);
            else if (Common.UI.Keys.PAGEDOWN === e.keyCode || Common.UI.Keys.PAGEUP === e.keyCode) me.move(Common.UI.Keys.PAGEDOWN === e.keyCode ? 10 : -10);
            else if (Common.UI.Keys.TAB !== e.keyCode) return;
            e.preventDefault();
        });
        me.list.on('mousemove', 'li[data-n]', function () { me.mark(+this.dataset.n); }).on('mousedown', function (e) { e.preventDefault(); }).on('click', 'li[data-n]', function () { me.run(me.shown[+this.dataset.n]); });
        me.outside = function (e) { !$(e.target).closest('.command-search, #slot-btn-commands').length && me.hide(true); };
        document.addEventListener('mousedown', me.outside, true);
        me.fill();
        me.input.focus();
    },

    // bKeep: the user already clicked somewhere else, the focus is theirs
    hide: function (bKeep) {
        if (!this.box) return;
        document.removeEventListener('mousedown', this.outside, true);
        this.box.remove();
        this.box = null;
        this.api && this.api.asc_enableKeyEvents(true);
        !bKeep && Common.NotificationCenter.trigger('edit:complete');
    },

    fill: function () {
        const me = this, query = me.input.val(), words = me.plain(query).split(' ').filter(Boolean);
        const recent = query.trim() ? null : me.recent().map(function (id) { return me.commands.find(function (c) { return c.id === id; }); }).filter(Boolean);
        me.shown = recent || me.search(query);
        me.list.empty();
        const note = recent ? recent.length ? me.textRecent : '' : me.shown.length ? '' : me.textNothing;
        note && me.list.append($('<li class="note" role="presentation">').append($('<span class="note">').text(note)));
        me.shown.forEach(function (command, n) {
            const $name = $('<span class="name">').attr('title', command.name);
            me.parts(command.name, words).forEach(function (part) { $name.append(part.on ? $('<mark>').text(part.text) : document.createTextNode(part.text)); });
            me.list.append($('<li role="option">').attr({'data-n': n, id: 'command-search-' + n, 'aria-disabled': !!command.disabled}).toggleClass('disabled', !!command.disabled).append($name)
                .append(command.where && $('<span class="where">').text(command.where).attr('title', command.where))
                .append(command.disabled ? $('<span class="where">').text(me.textDisabled) : command.keys && $('<span class="keys">').text(command.keys)));
        });
        me.current = -1;
        me.mark(me.shown.length ? 0 : -1);
        me.list.scrollTop(0);
    },

    // Cuts a name into parts, on: the letters that were typed. Marks are looked past, so the cut is made letter by letter
    parts: function (name, words) {
        const letters = Array.from(name.normalize('NFC')), plain = letters.map(function (c) { return Common.UI.CommandSearch.plain(c) || ' '; }), text = plain.map(function (c) { return c[0]; }).join(''), on = [];
        words.forEach(function (word) {
            let at = text.indexOf(word);
            for (let i = text.indexOf(' ' + word); at > 0 && i >= 0; i = -1) at = i + 1;
            for (let i = at; at >= 0 && i < at + word.length; i++) on[i] = true;
        });
        return letters.reduce(function (parts, letter, i) {
            const last = parts[parts.length - 1];
            if (last && last.on === !!on[i]) last.text += letter;
            else parts.push({text: letter, on: !!on[i]});
            return parts;
        }, []);
    },

    move: function (step) {
        if (this.shown.length) this.mark(Math.max(0, Math.min(this.shown.length - 1, 1 === Math.abs(step) ? (this.current + step + this.shown.length) % this.shown.length : this.current + step)), true);
    },

    mark: function (n, scroll) {
        this.current = n;
        const $li = this.list.children('li').removeClass('current').attr('aria-selected', false).filter('[data-n="' + n + '"]').addClass('current').attr('aria-selected', true);
        this.input.attr('aria-activedescendant', n < 0 ? null : 'command-search-' + n);
        scroll && $li[0] && $li[0].scrollIntoView({block: 'nearest'});
    },

    run: function (command) {
        if (!command || command.disabled) return;
        const me = this, recent = me.recent().filter(function (id) { return id !== command.id; });
        try { localStorage.setItem('commands-recent', JSON.stringify([command.id].concat(recent).slice(0, 6))); } catch (e) {}
        const open = 'menu' === command.kind || 'field' === command.kind;
        me.hide(open || 'tab' === command.kind || 'file' === command.kind);

        const $tab = $('.toolbar .tabs li a[data-tab="' + ('file' === command.kind ? 'file' : command.tab) + '"]');
        if ((open || 'file' === command.kind) && !$tab.parent().hasClass('active')) $tab[0] && $tab[0].click();
        // What is not a menu runs without leaving the tab the user is on
        _.delay(function () {
            const $more = $(command.el).closest('.more-container');
            if (open && $more.length && !$more.is(':visible')) $('.toolbar .panel[data-tab="' + command.tab + '"] .slot-btn-more button')[0].click();
            if ('field' === command.kind) {
                command.el.focus();
                command.el.select && command.el.select();
            } else
                command.el.click();
        }, open || 'file' === command.kind ? 60 : 0);
    }
}, Common.UI.CommandSearch || {});

Common.NotificationCenter.on('app:ready', function (mode) {
    mode && mode.isEdit !== false && Common.UI.CommandSearch.init();
});
