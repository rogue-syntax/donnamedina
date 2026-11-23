#pragma once
// A made-up DAW around the plugin, for video (film.exe --screen daw, 2026-11-22). Not any real DAW:
// a generic dark arrangement window (transport, tracks with clips and meters, ruler, playhead, piano
// roll) and the plugin in a floating window. The Donna Medina track's clips and piano roll show the
// real notes, its meter the real output level; the other tracks are invented and pulse on the beat.
// Screen units are 1920 x 1080; the film tool scales the whole frame (--scale 2 = 3840 x 2160).

#include "../../source/nanovg.h"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <string>
#include <vector>

namespace daw {

struct Note {
	double q0, q1;  // quarters from song start
	int pitch;
	float vel;      // 0..1
};

struct Frame {
	double quarters = 0, seconds = 0, bpm = 120;
	int tsNum = 4, tsDen = 4;
	float level = 0;     // synth output peak in this frame
	bool playing = true;
};

// The plugin window in this frame. x, y: the window's top-left corner (title bar), screen units, before
// scale; scale about the window's centre; frameAlpha: the frame and shadow (0 = no window);
// contentAlpha: the editor over the window's black content area (opening: black first, then the editor).
struct Window {
	float x = 0, y = 0;
	float scale = 1, frameAlpha = 1, contentAlpha = 1;
};

class Screen {
public:
	static constexpr float W = 1920, H = 1080;
	static constexpr float kTitleH = 28;

	// pluginW/H: the editor's size; notes: the synth's notes; endQ: where the song ends (quarters)
	void init(NVGcontext* vg, float pluginW, float pluginH, std::vector<Note> n, double endQ, const char* sansFontPath) {
		pw = pluginW;
		ph = pluginH;
		notes = std::move(n);
		endQuarters = std::max(4.0, endQ);
		spot("lower-right", win.x, win.y);
		font = "mono";
		if (sansFontPath && nvgCreateFont(vg, "daw-sans", sansFontPath) >= 0) font = "daw-sans";
		lowPitch = 127; highPitch = 0;
		for (const Note& x : notes) { lowPitch = std::min(lowPitch, x.pitch); highPitch = std::max(highPitch, x.pitch); }
		if (lowPitch > highPitch) { lowPitch = 48; highPitch = 72; }
		while (highPitch - lowPitch < 24) { lowPitch--; highPitch++; }
		buildClips();
	}

	// A named place for the window's top-left corner (screen units); false if the name is unknown.
	// The off-* places are just outside the screen, to slide the window in from or out to.
	bool spot(const std::string& name, float& x, float& y) const {
		const float ww = pw, wh = ph + kTitleH;
		const float left = 110, right = W - ww - 110, top = kRulerY + 40, bottom = H - wh - 92;
		if (name == "lower-right") { x = right; y = bottom; }
		else if (name == "lower-left") { x = left; y = bottom; }
		else if (name == "upper-right") { x = right; y = top; }
		else if (name == "upper-left") { x = left; y = top; }
		else if (name == "center") { x = (W - ww) / 2; y = (H - wh) / 2; }
		else if (name == "off-right") { x = W + 60; y = bottom; }
		else if (name == "off-left") { x = -ww - 60; y = bottom; }
		else if (name == "off-bottom") { x = right; y = H + 60; }
		else if (name == "off-top") { x = right; y = -wh - 60; }
		else return false;
		return true;
	}

	void setWindow(const Window& w) { win = w; }
	const Window& window() const { return win; }

	// where the editor is in this frame (screen units, after the window's scale)
	void pluginRect(float& x, float& y, float& w, float& h) const {
		const float cx = win.x + pw / 2, cy = win.y + (ph + kTitleH) / 2;
		x = cx + (win.x - cx) * win.scale;
		y = cy + (win.y + kTitleH - cy) * win.scale;
		w = pw * win.scale;
		h = ph * win.scale;
	}

	// Around the editor's drawScene: beginPlugin sets the transform and clip (false: no window this
	// frame, skip the editor); endPlugin darkens the editor while the window opens and restores.
	bool beginPlugin(NVGcontext* vg) const {
		if (win.frameAlpha <= 0.0f || win.contentAlpha <= 0.0f) return false;
		nvgSave(vg);
		windowTransform(vg);
		nvgTranslate(vg, win.x, win.y + kTitleH);
		nvgScissor(vg, 0, 0, pw, ph);
		return true;
	}
	void endPlugin(NVGcontext* vg) const {
		nvgResetScissor(vg);
		nvgGlobalAlpha(vg, 1.0f);  // the editor leaves its own alpha set
		if (win.contentAlpha < 1.0f) fill(vg, 0, 0, pw, ph, nvgRGBAf(0, 0, 0, 1.0f - win.contentAlpha));
		nvgRestore(vg);
	}

	// everything under the editor: the DAW and the plugin window's frame
	void draw(NVGcontext* vg, const Frame& f) {
		const double qpb = 4.0 * f.tsNum / std::max(1, f.tsDen);
		viewLen = qpb * 16.0;
		viewStart = std::max(0.0, f.quarters - viewLen * 0.3);

		fill(vg, 0, 0, W, H, nvgRGB(17, 18, 22));
		drawTopBar(vg, f, qpb);
		drawToolbar(vg);
		drawRuler(vg, qpb);
		for (int i = 0; i < kTracks; i++) drawTrack(vg, i, f, qpb);
		drawPianoRoll(vg, f, qpb);
		drawPlayhead(vg, f);
		drawStatusBar(vg, f);
		drawPluginWindow(vg);
	}

private:
	// ---- layout (screen units)
	static constexpr float kTopH = 44, kToolY = 44, kToolH = 32, kRulerY = 76, kRulerH = 26;
	static constexpr float kHeadW = 250, kTrackY = 102, kTrackH = 70;
	static constexpr int kTracks = 7, kSynthTrack = 2;
	static constexpr float kRollY = kTrackY + kTracks * kTrackH + 10, kRollKeysW = 64, kStatusH = 24;

	struct Clip { int track; double q0, q1; };
	struct TrackDef { const char* name; NVGcolor color; };

	float pw = 1248, ph = 542;
	Window win;
	std::vector<Note> notes;
	std::vector<Clip> clips;
	double endQuarters = 64, viewStart = 0, viewLen = 64;
	int lowPitch = 48, highPitch = 72;
	const char* font = "mono";

	static const TrackDef& track(int i) {
		static const TrackDef t[kTracks] = {
			{"Drums", nvgRGB(232, 128, 64)},   {"Bass", nvgRGB(214, 74, 96)},   {"Donna Medina", nvgRGB(64, 196, 255)},
			{"Strings", nvgRGB(156, 116, 232)}, {"Choir", nvgRGB(110, 190, 150)}, {"Organ", nvgRGB(220, 190, 90)},
			{"FX Rise", nvgRGB(120, 130, 150)}};
		return t[i];
	}

	static float hash(int a, int b) {
		unsigned h = unsigned(a) * 374761393u + unsigned(b) * 668265263u;
		h = (h ^ (h >> 13)) * 1274126177u;
		return float((h ^ (h >> 16)) & 0xFFFF) / 65535.0f;
	}

	float xOf(double q, float x0, float x1) const { return x0 + float((q - viewStart) / viewLen) * (x1 - x0); }

	void buildClips() {
		const double qpb = 4.0;  // invented clips on a 4/4 grid of the song
		const double bars = std::ceil(endQuarters / qpb);
		auto add = [&](int t, double b0, double b1) { if (b0 < bars) clips.push_back({t, b0 * qpb, std::min(b1, bars) * qpb}); };
		for (double b = 0; b < bars; b += 4) { add(0, b, b + 4); add(1, b, b + 4); }
		for (double b = 4; b < bars; b += 8) add(3, b, b + 8);
		for (double b = 8; b < bars; b += 16) add(4, b, b + 4);
		for (double b = 2; b < bars; b += 8) add(5, b, b + 2);
		for (double b = 7; b < bars; b += 8) add(6, b, b + 1);
		// the synth: clips where it plays, split at gaps of 2 bars or more
		std::vector<Note> s = notes;
		std::sort(s.begin(), s.end(), [](const Note& a, const Note& b) { return a.q0 < b.q0; });
		double c0 = -1, c1 = -1;
		for (const Note& n : s) {
			if (c0 < 0) { c0 = std::floor(n.q0 / qpb) * qpb; c1 = n.q1; continue; }
			if (n.q0 - c1 >= 2 * qpb) { clips.push_back({kSynthTrack, c0, std::ceil(c1 / qpb) * qpb}); c0 = std::floor(n.q0 / qpb) * qpb; }
			c1 = std::max(c1, n.q1);
		}
		if (c0 >= 0) clips.push_back({kSynthTrack, c0, std::max(c0 + qpb, std::ceil(c1 / qpb) * qpb)});
	}

	// ---- drawing helpers
	static void fill(NVGcontext* vg, float x, float y, float w, float h, NVGcolor c, float r = 0) {
		nvgBeginPath(vg);
		if (r > 0) nvgRoundedRect(vg, x, y, w, h, r); else nvgRect(vg, x, y, w, h);
		nvgFillColor(vg, c);
		nvgFill(vg);
	}
	static void stroke(NVGcontext* vg, float x, float y, float w, float h, NVGcolor c, float r = 0, float sw = 1) {
		nvgBeginPath(vg);
		if (r > 0) nvgRoundedRect(vg, x + 0.5f, y + 0.5f, w - 1, h - 1, r); else nvgRect(vg, x + 0.5f, y + 0.5f, w - 1, h - 1);
		nvgStrokeColor(vg, c);
		nvgStrokeWidth(vg, sw);
		nvgStroke(vg);
	}
	static void line(NVGcontext* vg, float x0, float y0, float x1, float y1, NVGcolor c, float sw = 1) {
		nvgBeginPath(vg);
		nvgMoveTo(vg, x0, y0);
		nvgLineTo(vg, x1, y1);
		nvgStrokeColor(vg, c);
		nvgStrokeWidth(vg, sw);
		nvgStroke(vg);
	}
	void text(NVGcontext* vg, float x, float y, const char* s, float size, NVGcolor c, int align = NVG_ALIGN_LEFT | NVG_ALIGN_MIDDLE,
	          bool mono = false) const {
		nvgFontFace(vg, mono ? "mono" : font);
		nvgFontSize(vg, size);
		nvgFillColor(vg, c);
		nvgTextAlign(vg, align);
		nvgText(vg, x, y, s, nullptr);
	}
	static NVGcolor alpha(NVGcolor c, float a) { c.a = a; return c; }

	// ---- parts
	void drawTopBar(NVGcontext* vg, const Frame& f, double qpb) {
		fill(vg, 0, 0, W, kTopH, nvgRGB(30, 32, 38));
		line(vg, 0, kTopH - 0.5f, W, kTopH - 0.5f, nvgRGB(12, 13, 16));
		const char* menu[] = {"File", "Edit", "View", "Insert", "Track", "Mix", "Window", "Help"};
		float x = 18;
		for (const char* m : menu) {
			text(vg, x, kTopH / 2, m, 15, nvgRGB(150, 156, 168));
			x += 22 + nvgTextBounds(vg, 0, 0, m, nullptr, nullptr);  // text() left the font and size set
		}
		// transport
		const float tx = 700, ty = 9, bw = 38, bh = 26;
		for (int i = 0; i < 5; i++) {
			const float bx = tx + i * (bw + 6);
			const bool on = (i == 2 && f.playing);
			fill(vg, bx, ty, bw, bh, on ? nvgRGB(36, 70, 48) : nvgRGB(42, 45, 53), 4);
			stroke(vg, bx, ty, bw, bh, nvgRGB(56, 60, 70), 4);
			const float cx = bx + bw / 2, cy = ty + bh / 2;
			nvgBeginPath(vg);
			switch (i) {
				case 0: nvgRect(vg, cx - 8, cy - 6, 2.5f, 12); nvgMoveTo(vg, cx + 7, cy - 6); nvgLineTo(vg, cx - 4, cy); nvgLineTo(vg, cx + 7, cy + 6); nvgClosePath(vg);
					nvgFillColor(vg, nvgRGB(150, 156, 168)); break;
				case 1: nvgRect(vg, cx - 6, cy - 6, 12, 12); nvgFillColor(vg, nvgRGB(150, 156, 168)); break;
				case 2: nvgMoveTo(vg, cx - 5, cy - 7); nvgLineTo(vg, cx + 8, cy); nvgLineTo(vg, cx - 5, cy + 7); nvgClosePath(vg);
					nvgFillColor(vg, on ? nvgRGB(96, 236, 130) : nvgRGB(150, 156, 168)); break;
				case 3: nvgCircle(vg, cx, cy, 6.5f); nvgFillColor(vg, nvgRGB(150, 48, 48)); break;
				default: nvgRoundedRect(vg, cx - 9, cy - 5, 18, 10, 4); nvgFillColor(vg, nvgRGB(64, 120, 170)); break;
			}
			nvgFill(vg);
		}
		// position: bar.beat.tick and time
		const float px = 940;
		fill(vg, px, 5, 230, 34, nvgRGB(12, 14, 18), 4);
		const double beatQ = 4.0 / std::max(1, f.tsDen);
		const int bar = int(std::floor(f.quarters / qpb)) + 1;
		const double inBar = f.quarters - (bar - 1) * qpb;
		const int beat = int(std::floor(inBar / beatQ)) + 1;
		const int tick = int(std::floor((inBar - (beat - 1) * beatQ) / beatQ * 960.0));
		char s[64];
		std::snprintf(s, sizeof(s), "%3d . %d . %03d", bar, beat, tick);
		text(vg, px + 12, 22, s, 20, nvgRGB(120, 220, 255), NVG_ALIGN_LEFT | NVG_ALIGN_MIDDLE, true);
		const int mins = int(f.seconds / 60.0);
		std::snprintf(s, sizeof(s), "%02d:%06.3f", mins, f.seconds - mins * 60.0);
		text(vg, px + 220, 22, s, 13, nvgRGB(110, 118, 130), NVG_ALIGN_RIGHT | NVG_ALIGN_MIDDLE, true);
		// tempo and signature
		fill(vg, px + 240, 5, 128, 34, nvgRGB(12, 14, 18), 4);
		std::snprintf(s, sizeof(s), "%.2f", f.bpm);
		text(vg, px + 252, 22, s, 18, nvgRGB(200, 206, 216), NVG_ALIGN_LEFT | NVG_ALIGN_MIDDLE, true);
		text(vg, px + 340, 22, "BPM", 11, nvgRGB(110, 118, 130), NVG_ALIGN_CENTER | NVG_ALIGN_MIDDLE);
		std::snprintf(s, sizeof(s), "%d/%d", f.tsNum, f.tsDen);
		fill(vg, px + 378, 5, 56, 34, nvgRGB(12, 14, 18), 4);
		text(vg, px + 406, 22, s, 16, nvgRGB(200, 206, 216), NVG_ALIGN_CENTER | NVG_ALIGN_MIDDLE, true);
		// CPU meter
		text(vg, W - 190, kTopH / 2, "CPU", 12, nvgRGB(110, 118, 130));
		for (int i = 0; i < 10; i++)
			fill(vg, W - 156 + i * 9, 16, 6, 12, i < 3 ? nvgRGB(70, 180, 110) : nvgRGB(44, 48, 56), 1);
		text(vg, W - 20, kTopH / 2, "48 kHz", 12, nvgRGB(110, 118, 130), NVG_ALIGN_RIGHT | NVG_ALIGN_MIDDLE);
	}

	void drawToolbar(NVGcontext* vg) {
		fill(vg, 0, kToolY, W, kToolH, nvgRGB(24, 26, 31));
		line(vg, 0, kToolY + kToolH - 0.5f, W, kToolY + kToolH - 0.5f, nvgRGB(12, 13, 16));
		for (int i = 0; i < 6; i++) {
			const float x = 14 + i * 32;
			fill(vg, x, kToolY + 5, 26, 22, i == 0 ? nvgRGB(52, 74, 96) : nvgRGB(38, 41, 48), 3);
			line(vg, x + 8, kToolY + 11, x + 18, kToolY + 21, nvgRGB(150, 156, 168), 1.5f);
		}
		text(vg, 230, kToolY + kToolH / 2, "Snap", 13, nvgRGB(110, 118, 130));
		fill(vg, 268, kToolY + 6, 54, 20, nvgRGB(38, 41, 48), 3);
		text(vg, 295, kToolY + kToolH / 2, "1/16", 13, nvgRGB(170, 176, 188), NVG_ALIGN_CENTER | NVG_ALIGN_MIDDLE);
		text(vg, W / 2, kToolY + kToolH / 2, "Untitled Session", 13, nvgRGB(110, 118, 130), NVG_ALIGN_CENTER | NVG_ALIGN_MIDDLE);
	}

	void drawRuler(NVGcontext* vg, double qpb) {
		const float x0 = kHeadW, x1 = W;
		fill(vg, 0, kRulerY, W, kRulerH, nvgRGB(26, 28, 33));
		line(vg, 0, kRulerY + kRulerH - 0.5f, W, kRulerY + kRulerH - 0.5f, nvgRGB(12, 13, 16));
		text(vg, 14, kRulerY + kRulerH / 2, "Tracks", 13, nvgRGB(110, 118, 130));
		nvgSave(vg);
		nvgScissor(vg, x0, kRulerY, x1 - x0, kRulerH);
		const int b0 = int(std::floor(viewStart / qpb)), b1 = int(std::ceil((viewStart + viewLen) / qpb));
		char s[16];
		for (int b = b0; b <= b1; b++) {
			const float x = xOf(b * qpb, x0, x1);
			line(vg, x + 0.5f, kRulerY + 8, x + 0.5f, kRulerY + kRulerH, nvgRGB(70, 75, 86));
			std::snprintf(s, sizeof(s), "%d", b + 1);
			text(vg, x + 5, kRulerY + 11, s, 12, nvgRGB(140, 146, 158));
			for (int k = 1; k < 4; k++) {
				const float xk = xOf((b + k / 4.0) * qpb, x0, x1);
				line(vg, xk + 0.5f, kRulerY + 18, xk + 0.5f, kRulerY + kRulerH, nvgRGB(46, 50, 58));
			}
		}
		nvgRestore(vg);
	}

	float fakeLevel(int t, const Frame& f) const {
		if (!f.playing) return 0.0f;
		bool active = false;
		for (const Clip& c : clips) if (c.track == t && f.quarters >= c.q0 && f.quarters < c.q1) active = true;
		if (!active) return 0.0f;
		const double q = f.quarters;
		const float ph1 = float(q - std::floor(q)), ph2 = float(q * 2 - std::floor(q * 2));
		switch (t) {
			case 0: return 0.25f + 0.65f * std::exp(-ph1 * 7.0f);
			case 1: return 0.2f + 0.5f * std::exp(-ph2 * 5.0f);
			case 3: return 0.45f + 0.06f * std::sin(float(q) * 1.7f);
			case 4: return 0.38f + 0.08f * std::sin(float(q) * 0.9f);
			case 5: return 0.3f + 0.35f * std::exp(-ph1 * 3.0f);
			default: return 0.2f + 0.5f * float((q - std::floor(q / 4) * 4) / 4.0);
		}
	}

	void drawMeter(NVGcontext* vg, float x, float y, float w, float h, float v) const {
		fill(vg, x, y, w, h, nvgRGB(10, 11, 14), 1);
		v = std::max(0.0f, std::min(1.0f, v));
		const float mh = h * v;
		nvgBeginPath(vg);
		nvgRect(vg, x + 1, y + h - mh, w - 2, mh);
		nvgFillPaint(vg, nvgLinearGradient(vg, 0, y + h, 0, y, nvgRGB(60, 200, 110), nvgRGB(240, 70, 60)));
		nvgFill(vg);
	}

	void drawTrack(NVGcontext* vg, int i, const Frame& f, double qpb) {
		const TrackDef& td = track(i);
		const float y = kTrackY + i * kTrackH, x0 = kHeadW, x1 = W;
		const bool synth = (i == kSynthTrack);
		// header
		fill(vg, 0, y, kHeadW, kTrackH, synth ? nvgRGB(34, 40, 50) : nvgRGB(27, 29, 35));
		fill(vg, 0, y, 5, kTrackH, td.color);
		line(vg, 0, y + kTrackH - 0.5f, W, y + kTrackH - 0.5f, nvgRGB(14, 15, 18));
		char num[8];
		std::snprintf(num, sizeof(num), "%d", i + 1);
		text(vg, 16, y + 20, num, 12, nvgRGB(100, 106, 118));
		text(vg, 34, y + 20, td.name, 15, synth ? nvgRGB(220, 236, 250) : nvgRGB(176, 182, 194));
		const char* btn[] = {"M", "S", "R"};
		for (int k = 0; k < 3; k++) {
			const float bx = 34 + k * 26, by = y + 38;
			fill(vg, bx, by, 22, 18, (k == 2 && synth) ? nvgRGB(110, 36, 40) : nvgRGB(40, 43, 51), 3);
			text(vg, bx + 11, by + 9.5f, btn[k], 11, nvgRGB(150, 156, 168), NVG_ALIGN_CENTER | NVG_ALIGN_MIDDLE);
		}
		// volume slider
		fill(vg, 120, y + 46, 90, 3, nvgRGB(44, 48, 56), 1.5f);
		const float vx = 120 + 90 * (0.55f + 0.2f * hash(i, 7));
		fill(vg, vx - 5, y + 40, 10, 14, nvgRGB(150, 156, 168), 2);
		// meter (stereo pair)
		float lv;
		if (synth) {
			const float db = f.level > 1e-5f ? 20.0f * std::log10(f.level) : -96.0f;
			lv = (db + 48.0f) / 48.0f;
		} else {
			lv = fakeLevel(i, f);
		}
		drawMeter(vg, 222, y + 8, 7, kTrackH - 16, lv);
		drawMeter(vg, 231, y + 8, 7, kTrackH - 16, lv * (synth ? 0.97f : 0.92f));

		// lane
		nvgSave(vg);
		nvgScissor(vg, x0, y, x1 - x0, kTrackH - 1);
		fill(vg, x0, y, x1 - x0, kTrackH - 1, synth ? nvgRGB(22, 26, 32) : nvgRGB(19, 20, 24));
		const int b0 = int(std::floor(viewStart / qpb)), b1 = int(std::ceil((viewStart + viewLen) / qpb));
		for (int b = b0; b <= b1; b++) {
			const float x = xOf(b * qpb, x0, x1);
			line(vg, x + 0.5f, y, x + 0.5f, y + kTrackH, nvgRGB(32, 35, 41));
		}
		for (const Clip& c : clips) {
			if (c.track != i || c.q1 < viewStart || c.q0 > viewStart + viewLen) continue;
			const float cx0 = xOf(c.q0, x0, x1) + 1, cx1 = xOf(c.q1, x0, x1) - 1;
			const float cy = y + 4, ch = kTrackH - 9;
			fill(vg, cx0, cy, cx1 - cx0, ch, alpha(td.color, 0.30f), 4);
			fill(vg, cx0, cy, cx1 - cx0, 15, alpha(td.color, 0.75f), 4);
			stroke(vg, cx0, cy, cx1 - cx0, ch, alpha(td.color, 0.9f), 4);
			nvgSave(vg);
			nvgIntersectScissor(vg, cx0, cy, cx1 - cx0, ch);
			text(vg, cx0 + 6, cy + 8, td.name, 11, nvgRGB(16, 18, 22));
			const float iy = cy + 18, ih = ch - 22;
			if (synth) {
				for (const Note& n : notes) {
					if (n.q1 < c.q0 || n.q0 > c.q1) continue;
					const float nx0 = xOf(n.q0, x0, x1), nx1 = std::max(nx0 + 2, xOf(n.q1, x0, x1));
					const float ny = iy + ih * (1.0f - float(n.pitch - lowPitch) / float(highPitch - lowPitch + 1));
					fill(vg, nx0, ny - 1.5f, nx1 - nx0, 3, nvgRGBA(210, 240, 255, 230), 1);
				}
			} else if (i == 0) {
				for (double q = c.q0; q < c.q1; q += 0.5) {
					const float x = xOf(q, x0, x1);
					const float hgt = (std::fmod(q, 1.0) < 0.25 ? 1.0f : 0.45f) * ih;
					fill(vg, x, iy + ih - hgt, 2, hgt, alpha(td.color, 0.85f));
				}
			} else {
				// a waveform-like band
				nvgBeginPath(vg);
				const int steps = int((cx1 - cx0) / 3);
				for (int k = 0; k <= steps; k++) {
					const float x = cx0 + k * 3.0f;
					const float a = 0.25f + 0.75f * hash(i * 131 + int(c.q0), k);
					const float yy = iy + ih / 2 - a * ih / 2;
					if (k == 0) nvgMoveTo(vg, x, yy); else nvgLineTo(vg, x, yy);
				}
				for (int k = steps; k >= 0; k--) {
					const float x = cx0 + k * 3.0f;
					const float a = 0.25f + 0.75f * hash(i * 131 + int(c.q0), k);
					nvgLineTo(vg, x, iy + ih / 2 + a * ih / 2);
				}
				nvgClosePath(vg);
				nvgFillColor(vg, alpha(td.color, 0.7f));
				nvgFill(vg);
			}
			nvgRestore(vg);
		}
		nvgRestore(vg);
	}

	void drawPianoRoll(NVGcontext* vg, const Frame& f, double qpb) {
		const float y0 = kRollY, y1 = H - kStatusH, x0 = kRollKeysW, x1 = W;
		fill(vg, 0, y0 - 10, W, 10, nvgRGB(12, 13, 16));
		fill(vg, 0, y0, W, 24, nvgRGB(30, 32, 38));
		text(vg, 14, y0 + 12, "Piano Roll  -  Donna Medina", 13, nvgRGB(170, 176, 188));
		const float gy = y0 + 24, gh = y1 - gy;
		const int rows = highPitch - lowPitch + 1;
		const float rh = gh / rows;
		nvgSave(vg);
		nvgScissor(vg, 0, gy, W, gh);
		for (int r = 0; r < rows; r++) {
			const int p = highPitch - r;
			const bool black = (p % 12 == 1 || p % 12 == 3 || p % 12 == 6 || p % 12 == 8 || p % 12 == 10);
			const float ry = gy + r * rh;
			fill(vg, x0, ry, x1 - x0, rh, black ? nvgRGB(20, 21, 25) : nvgRGB(25, 27, 32));
			bool sounding = false;
			for (const Note& n : notes) if (n.pitch == p && f.quarters >= n.q0 && f.quarters < n.q1) sounding = true;
			fill(vg, 0, ry, kRollKeysW, rh - 0.5f, sounding ? nvgRGB(64, 196, 255) : (black ? nvgRGB(28, 30, 34) : nvgRGB(196, 200, 206)));
			if (p % 12 == 0) {
				char s[8];
				std::snprintf(s, sizeof(s), "C%d", p / 12 - 1);
				text(vg, kRollKeysW - 4, ry + rh / 2, s, std::min(11.0f, rh), nvgRGB(60, 64, 72), NVG_ALIGN_RIGHT | NVG_ALIGN_MIDDLE);
			}
		}
		const int b0 = int(std::floor(viewStart / qpb)), b1 = int(std::ceil((viewStart + viewLen) / qpb));
		for (int b = b0; b <= b1; b++)
			for (int k = 0; k < 4; k++) {
				const float x = xOf((b + k / 4.0) * qpb, x0, x1);
				line(vg, x + 0.5f, gy, x + 0.5f, y1, k == 0 ? nvgRGB(46, 50, 58) : nvgRGB(32, 35, 41));
			}
		nvgIntersectScissor(vg, x0, gy, x1 - x0, gh);
		for (const Note& n : notes) {
			if (n.q1 < viewStart || n.q0 > viewStart + viewLen || n.pitch < lowPitch || n.pitch > highPitch) continue;
			const float nx0 = xOf(n.q0, x0, x1), nx1 = std::max(nx0 + 3, xOf(n.q1, x0, x1));
			const float ny = gy + (highPitch - n.pitch) * rh;
			const bool on = f.quarters >= n.q0 && f.quarters < n.q1;
			const NVGcolor c = on ? nvgRGB(150, 230, 255) : nvgRGB(40, 140, 200);
			fill(vg, nx0, ny + 1, nx1 - nx0, rh - 2, alpha(c, 0.55f + 0.45f * n.vel), 2);
			stroke(vg, nx0, ny + 1, nx1 - nx0, rh - 2, on ? nvgRGB(230, 250, 255) : nvgRGB(24, 90, 140), 2);
		}
		nvgRestore(vg);
	}

	void drawPlayhead(NVGcontext* vg, const Frame& f) {
		const float x = xOf(f.quarters, kHeadW, W);
		if (x >= kHeadW && x <= W) {
			line(vg, x, kRulerY, x, kTrackY + kTracks * kTrackH, nvgRGBA(235, 240, 250, 220), 1.5f);
			nvgBeginPath(vg);
			nvgMoveTo(vg, x - 6, kRulerY);
			nvgLineTo(vg, x + 6, kRulerY);
			nvgLineTo(vg, x, kRulerY + 9);
			nvgClosePath(vg);
			nvgFillColor(vg, nvgRGB(235, 240, 250));
			nvgFill(vg);
		}
		const float xr = xOf(f.quarters, kRollKeysW, W);
		if (xr >= kRollKeysW && xr <= W) line(vg, xr, kRollY + 24, xr, H - kStatusH, nvgRGBA(235, 240, 250, 200), 1.5f);
	}

	void drawStatusBar(NVGcontext* vg, const Frame& f) {
		fill(vg, 0, H - kStatusH, W, kStatusH, nvgRGB(30, 32, 38));
		text(vg, 14, H - kStatusH / 2, f.playing ? "Playing" : "Stopped", 12, nvgRGB(110, 118, 130));
		text(vg, W - 14, H - kStatusH / 2, "7 tracks   1 instrument plugin", 12, nvgRGB(110, 118, 130), NVG_ALIGN_RIGHT | NVG_ALIGN_MIDDLE);
	}

	// scale about the window's centre
	void windowTransform(NVGcontext* vg) const {
		if (win.scale == 1.0f) return;
		const float cx = win.x + pw / 2, cy = win.y + (ph + kTitleH) / 2;
		nvgTranslate(vg, cx, cy);
		nvgScale(vg, win.scale, win.scale);
		nvgTranslate(vg, -cx, -cy);
	}

	void drawPluginWindow(NVGcontext* vg) {
		if (win.frameAlpha <= 0.0f) return;
		nvgSave(vg);
		windowTransform(vg);
		nvgGlobalAlpha(vg, std::min(1.0f, win.frameAlpha));
		const float winX = win.x, winY = win.y;
		const float x = winX - 1, y = winY - 1, w = pw + 2, h = ph + kTitleH + 2;
		// shadow
		nvgBeginPath(vg);
		nvgRect(vg, x - 40, y - 30, w + 80, h + 80);
		nvgFillPaint(vg, nvgBoxGradient(vg, x, y + 10, w, h, 8, 40, nvgRGBA(0, 0, 0, 170), nvgRGBA(0, 0, 0, 0)));
		nvgFill(vg);
		fill(vg, x, y, w, h, nvgRGB(8, 9, 11), 5);
		// title bar
		nvgBeginPath(vg);
		nvgRoundedRectVarying(vg, x, y, w, kTitleH + 1, 5, 5, 0, 0);
		nvgFillColor(vg, nvgRGB(40, 43, 51));
		nvgFill(vg);
		fill(vg, winX + 10, winY + 8, 12, 12, nvgRGB(64, 196, 255), 3);
		text(vg, winX + 30, winY + kTitleH / 2, "Donna Medina", 14, nvgRGB(210, 216, 226));
		text(vg, winX + 132, winY + kTitleH / 2, "-  Track 3", 13, nvgRGB(120, 126, 138));
		for (int k = 0; k < 3; k++) {
			const float bx = winX + pw - 26 - k * 26, cy = winY + kTitleH / 2;
			if (k == 0) { line(vg, bx + 4, cy - 5, bx + 14, cy + 5, nvgRGB(150, 156, 168), 1.5f); line(vg, bx + 14, cy - 5, bx + 4, cy + 5, nvgRGB(150, 156, 168), 1.5f); }
			else if (k == 1) stroke(vg, bx + 4, cy - 5, 10, 10, nvgRGB(150, 156, 168));
			else line(vg, bx + 4, cy + 4, bx + 14, cy + 4, nvgRGB(150, 156, 168), 1.5f);
		}
		fill(vg, winX, winY + kTitleH, pw, ph, nvgRGB(0, 0, 0));
		nvgRestore(vg);
	}
};

} // namespace daw
