
#ifndef __BASEPROCESSOR_H_INCLUDED__
#define __BASEPROCESSOR_H_INCLUDED__


#include "DXGenerator.h"
//#include "Map.h"

#include "public.sdk/source/vst/vstaudioeffect.h"
#include "public.sdk/source/vst/utility/ringbuffer.h"
#include "base/source/timer.h"
#include "pluginterfaces/vst/ivstevents.h"
#include "pluginterfaces/vst/ivstparameterchanges.h"
#include "constants.h"
#include "scopeCapture.h"
#include "videoRecord.h"
#include <atomic>
#include <malloc.h>
#include <new>
#include <math.h>

namespace Steinberg {
namespace Vst {
namespace rs {

//-----------------------------------------------------------------------------
class BaseProcessor : public AudioEffect, public ITimerCallback
{
public:
	BaseProcessor ();
	~BaseProcessor ();

	// The voice bank (generators -> VoiceBank, VoiceBank.h) is alignas(32), and C++14's plain new
	// only gives 16 (warning C4316). The bank code uses unaligned loads, so this was never a crash,
	// but the processor now gets the alignment its members declare. release()'s delete this goes
	// through the deleting destructor, so it reaches this operator delete too.
	static void* operator new (size_t n) {
		if (void* p = _aligned_malloc(n, 32)) return p;
		throw std::bad_alloc();
	}
	static void operator delete (void* p) { _aligned_free(p); }

	tresult PLUGIN_API initialize (FUnknown* context) SMTG_OVERRIDE;
	tresult PLUGIN_API terminate () SMTG_OVERRIDE;

	// B-10: messages to the controller must not be allocated/sent on the audio thread.
	// sendDoubleAttr/sendPidVal/sendIntAttr called from inside process() only queue the message
	// (preallocated lock-free ring, no allocation); a main-thread timer sends them. Called from
	// any other thread they send immediately, as before.
	struct QueuedMsg {
		enum Kind : uint8 { kDoubleAttr, kPidVal, kIntAttr };
		uint8 kind = kDoubleAttr;
		char id = 0;                 // message ID: the controller dispatches on the first char
		const char* attr = nullptr;  // attribute name (string literal) for kDoubleAttr/kIntAttr
		double a = 0.0;              // value, or pid for kPidVal
		double b = 0.0;              // value for kPidVal
	};
	static const uint32 kMsgQueueSize = 4096;  // a preset change queues ~70
	static const uint32 kMsgTimerMs = 15;
	OneReaderOneWriter::RingBuffer<QueuedMsg> msgQueue;
	Timer* msgTimer = nullptr;
	uint32 msgQueueDropped = 0;  // messages lost because the queue was full (should stay 0)
	void onTimer (Timer* timer) SMTG_OVERRIDE;
	void flushMessageQueue ();   // sends all queued messages (main thread)
	void sendNowOrQueue (const QueuedMsg& m, bool fromQueue = false);

	// Scope: the render loop pushes the output into `scope` while scopeEnabled (the controller turns
	// it on while the editor is open); onTimer sends each new frame (sendScopeFrame).
	ScopeCapture scope;
	std::atomic<bool> scopeEnabled {false};
	bool scopeLastSentSilent = false;
	void sendScopeFrame ();   // main thread

	// Voice strip: updateVoiceStates (audio thread, after each rendered chunk while scopeEnabled) writes
	// one voiceStateByte per pitch; sendVoiceStates (timer) sends them when they changed.
	std::atomic<uint8> voiceStates[128] = {};
	uint8 voiceStatesSent[128] = {};
	bool voiceStatesSentValid = false;
	void updateVoiceStates ();
	void sendVoiceStates ();  // main thread

	// Playheads: updateVoiceStates also writes the kPlayheadSlots most recently started voices
	// (each field atomic; a torn slot only misplaces a dot for one frame); sendPlayheads (timer).
	std::atomic<int> phPitch[kPlayheadSlots];
	std::atomic<float> phAge[kPlayheadSlots], phRel[kPlayheadSlots], phLevel[kPlayheadSlots];
	std::atomic<float> phSrc[kPlayheadSlots][6];
	bool playheadsLastSentEmpty = false;
	void clearPlayheads ();
	void sendPlayheads ();  // main thread

	// Output peak: the render loop folds each chunk's peak in (notePeak, audio thread, while
	// scopeEnabled); sendPeak (timer) takes it and sends PMSG_PEAK_CHAR.
	std::atomic<float> outPeak {0.0f};
	bool peakLastSentZero = false;
	void notePeak (float blockPeak);
	void sendPeak ();  // main thread
	static bool onAudioThread ();  // true while inside process() on this thread

	enum {
		
		kNumPrograms = 13,  // 7 written in code + the preset files (factoryPresetFiles.h)
		//GENCOUNT = 2,
		EVENTBUFFER = 1024,//expand?//or shrink?was 240
		EVENTS_DONE = 99999999,
		NVOICES = (PARTVOICES * 2),       //max polyphony
		SUSTAIN = 128
	};

	int64 myInstanceId = 0;

#ifdef RS_VIDEO_RECORD
	videorec::Recorder videoRecorder;  // recording builds only (videoRecord.h)
#endif

	ParamValue* params;
	ParamValue floatParams[GPARAMS];

	//ParamValue* floatParamsP[32];

	//std::vector<ParamValue> genParams;
	ParamValue* gen1Params;
	ParamValue* gen2Params;

	

	DXGenerator generators[GENCOUNT];
	void recalculate();

	int32 genRecalcIdx = 0;
	int32 genCountIdx = 0;

	
	virtual void doProcessing (ProcessData& data) = 0;
	virtual bool bypassProcessing (ProcessData& data);
	virtual void processEvents(IEventList* /*events*/) {};
	virtual void preProcess(ProcessData& data) {};
	virtual void checkSilence (ProcessData& data);
	virtual void setBypass (bool state, int32 sampleOffset);
	virtual bool processParameterChanges (IParameterChanges* changes);
	virtual void setParameter (ParamID index, ParamValue newValue, int32 sampleOffset);
	virtual void allocParameters (int32 numParams);
	tresult PLUGIN_API sendDoubleAttr(const char* msgID, const char* attrID, const double& value);
	tresult PLUGIN_API sendPidVal(const char* msgID, const double& pid, const double& val );
	tresult PLUGIN_API sendIntAttr(const char* msgID, const char* attrID, const int& value);
	//tresult PLUGIN_API sendDoubleAttr(const int* msgID, const char*, const double& value);

	virtual bool hasProgram () const { return false; }
	virtual uint32 getCurrentProgram () const { return 0; }
	virtual void setCurrentProgram (uint32 val) {}
	virtual void setCurrentProgramNormalized (ParamValue val) {}

	bool isBypassed () const { return bypassState; }
	double getSampleRate () const { return processSetup.sampleRate; }

	tresult PLUGIN_API notify(IMessage* message) SMTG_OVERRIDE;

	tresult PLUGIN_API process (ProcessData& data) SMTG_OVERRIDE;

	tresult PLUGIN_API setupProcessing (ProcessSetup& setup) SMTG_OVERRIDE;
	tresult PLUGIN_API setActive (TBool state) SMTG_OVERRIDE;
	tresult PLUGIN_API setBusArrangements (SpeakerArrangement* inputs, int32 numIns,
	                                       SpeakerArrangement* outputs, int32 numOuts) SMTG_OVERRIDE;

	tresult PLUGIN_API setState (IBStream* state) SMTG_OVERRIDE;
	tresult PLUGIN_API getState (IBStream* state) SMTG_OVERRIDE;


	uint32 numParams;
	int32 bypassRamp;

	float* bypassBuffer0;
	float* bypassBuffer1;

	bool bypassState;


	Map::hash<std::string, int> paramKeys;
	void addParameter(char * titler, char * units, int32 stepCount, ParamValue defaultNormalizedValue, int32 flags, int32 tag);
	
	int vertSwitchPids[_GEN_STEP_PARAM_COUNT_] = { OSC_, WIDTH_ENV_SRC, TUNE_ENV_SRC, FINE_ENV_SRC, OCT_, OCT_ENV_SRC, INT_, INT_ENV_SRC, MOD_OSC_, MOD_TYPE_, MOD_GAIN_ENV_SRC, MOD_WIDTH_ENV_SRC, MOD_TUNE_ENV_SRC, MOD_FINE_ENV_SRC, MOD_OCT_, MOD_OCT_ENV_SRC, MOD_INT_, MOD_INT_ENV_SRC, MOD_BEAT_, MOD_BEAT_ENV_SRC, GAIN_ENV_SRC, FILTER_ENV_SRC, PAN_LR_ENV_SRC };


	///////////////////////////////

	//THIS IS STARTUP SOUND
	/*
	const float presetParams[NPARAMS] = {
		0.0, //Osc Type
		0.5, //width
		0.5, //w_env
		0.0, //w_env_s
		0.5, //Tune
		0.5, //Tune env
		0.0, //TuneEnvSource
		0.5, //fine
		0.5, //
		0.0, //
		0.4, //oct
		0.5, //
		0.0, //
		0.0, //int
		0.5, //
		0.0, //
		0.0, //Mod osc
		0.0, //Mod ty
		0.0, //gain
		0.5, //
		0.0, //
		0.5, //width
		0.5, //
		0.0, //
		0.5, //tune
		0.5, //
		0.0, //
		0.5,//fine
		0.5, //
		0.0, //
		0.4, //oct
		0.5, //
		0.0, //
		0.0, //int
		0.5, //
		0.0, //
		0.0, //beat
		0.5, //
		0.0, //
		0.75, //gain
		0.5,//
		0.0,//
		0.0,//filter
		0.5,//
		0.0,//
		0.5,//triW
		0.5,//modtriW
		0.0,
		0.0,
		0.0,//99

		0.0, //Osc Type
		0.5, //width
		0.5, //w_env
		0.0, //w_env_s
		0.5, //Tune
		0.5, //Tune env
		0.0, //TuneEnvSource
		0.5, //fine
		0.5, //
		0.0, //
		0.4, //oct
		0.5, //
		0.0, //
		0.0, //int
		0.5, //
		0.0, //
		0.0, //Mod osc
		0.0, //Mod ty
		0.0, //gain
		0.5, //
		0.0, //
		0.5, //width
		0.5, //
		0.0, //
		0.5, //tune
		0.5, //
		0.0, //
		0.5,//fine
		0.5, //
		0.0, //
		0.4, //oct
		0.5, //
		0.0, //
		0.0, //int
		0.5, //
		0.0, //
		0.0, //beat
		0.5, //
		0.0, //
		0.75, //gain
		0.5,//
		0.0,//
		0.0,//filter
		0.5,//
		0.0,//
		0.5,//triW
		0.5,//modtriW
		0.0,
		0.0,
		0.0

	};
	*/


};


}
}
} // namespace

#endif