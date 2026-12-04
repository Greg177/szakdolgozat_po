import numpy as np
import time

from one_ai.config import AiSettings
from one_ai.executor.executor import ExecutionResult
from one_ai.llm.schema import IntentName
from one_ai.pipeline import CONFIRM_PROMPT, VoicePipeline, VoicePipelineState
from one_ai.stt.recorder import END_REASON_SILENCE
from one_ai.stt.recorder import Utterance
from one_ai.stt.transcriber import Transcription
from one_ai.dialog import Exchange

ANSWER = ExecutionResult(text = "Rendben, indítom: Spotify.", ok = True, intent = IntentName.APP_OPEN)
EXCHANGE = Exchange(request = "nyisd meg a spotify-t", result = ANSWER)

class FakeDialog:
    def __init__(
            self, 
            result = EXCHANGE, 
            error: Exception | None = None,
            awaiting: list[bool] | None = None,
    ) -> None:
        self._result = result
        self._error = error
        self._awaiting = list(awaiting or [False])
        self.texts: list[str] = []
        self.closed = False

    @property
    def awaiting_confirmation(self) -> bool:
        return self._awaiting.pop(0) if self._awaiting else False

    def handle(self, text: str):
        self.texts.append(text)

        if self._error is not None:
            raise self._error

        return self._result

    def close(self) -> None:
        self.closed = True

class FakeTranscriber:
    def __init__(self) -> None:
        self.unloaded = False

    def unload(self) -> None:
        self.unloaded = True

def build_pipeline(dialog, on_response = None) -> VoicePipeline:
    pipeline = VoicePipeline(settings = AiSettings(voice_enabled = False), on_response = on_response)
    pipeline._dialog = dialog
    return pipeline

def test_the_answer_reaches_the_callback():
    recieved: list[ExecutionResult] = []
    dialog = FakeDialog()

    build_pipeline(dialog, recieved.append)._answer("Jarvis, nyisd meg a spotify-t")

    assert dialog.texts == ["Jarvis, nyisd meg a spotify-t"]
    assert recieved == [EXCHANGE]

def test_missing_dialog_manager_produces_no_answer():
    recieved: list[ExecutionResult] = []

    build_pipeline(None, recieved.append)._answer("Jarvis, szia")

    assert recieved == []

def test_a_silent_dialog_result_is_not_forwarded():
    recieved: list[ExecutionResult] = []

    build_pipeline(FakeDialog(result = None), recieved.append)._answer("Jarvis")

    assert recieved == []

def test_a_failing_dialog_does_not_stop_the_pipeline():
    recieved: list[ExecutionResult] = []

    build_pipeline(FakeDialog(error = RuntimeError("ollama")), recieved.append)._answer("Jarvis, szia")

    assert recieved == []

def test_a_failing_callback_does_not_stop_the_pipeline():
    def explode(result: ExecutionResult) -> None:
        raise RuntimeError("a backend elszallt")

    build_pipeline(FakeDialog(), explode)._answer("Jarvis, szia")

def test_stop_closes_the_dialog_manager():
    dialog = FakeDialog()
    pipeline = build_pipeline(dialog)

    pipeline.stop()

    assert dialog.closed is True
    assert pipeline._dialog is None

def test_stop_unloads_the_whisper_model():
    transcriber = FakeTranscriber()
    pipeline = build_pipeline(FakeDialog())
    pipeline._transcriber = transcriber

    pipeline.stop()

    assert transcriber.unloaded is True
    assert pipeline._transcriber is None

def test_stop_closes_the_dialog_even_without_a_transcriber():
    dialog = FakeDialog()
    pipeline = build_pipeline(dialog)
    pipeline._transcriber = None

    pipeline.stop()

    assert dialog.closed is True

class FakeSpeaker:
    def __init__(self) -> None:
        self.spoken: list[str] = []
        self.closed = False

    def speak(self, text: str) -> bool:
        self.spoken.append(text)
        return True

    def close(self) -> None:
        self.closed = True


class FakeRingBuffer:
    def __init__(self) -> None:
        self.clears = 0

    def clear(self) -> None:
        self.clears += 1

class FakeMic:
    def __init__(self) -> None:
        self.prerolls = 0
        self.drains = 0
        self.ring_buffer = FakeRingBuffer()

    def read_preroll(self, seconds: float):
        self.prerolls += 1
        return np.zeros(8, dtype = np.int16)

    def drain(self) -> None:
        self.drains += 1

    def read(self, timeout: float = 1.0):
        return np.zeros(8, dtype = np.int16)

class FakeRecorder:
    def __init__(self, has_speech: bool = True) -> None:
        self._end_reason = END_REASON_SILENCE if has_speech else "no_audio"
        self.prerolls: list[object] = []

    def record(self, read_frame, preroll = None, should_stop = None) -> Utterance:
        self.prerolls.append(preroll)

        if should_stop is not None:
            should_stop()

        return Utterance(
            audio = np.zeros(16, dtype = np.int16),
            duration_sec = 1.0,
            end_reason = self._end_reason,
        )

class FakeAudioTranscriber:
    def __init__(self, texts: list[str] | None = None) -> None:
        self._texts = list(texts or ["Jarvis, allitsd le a gepet"])
        self.prompts: list[str | None] = []

    def transcribe(self, audio, initial_prompt = None) -> Transcription:
        self.prompts.append(initial_prompt)
        text = self._texts.pop(0) if self._texts else ""
        return Transcription(text = text, language = "hu", duration_sec = 1.0)

class FakeDetector:
    def __init__(self) -> None:
        self.resets = 0

    def reset(self) -> None:
        self.resets += 1

def run_exchange(dialog, speaker = None, transcripts = None, has_speech = True):
    pipeline = VoicePipeline(settings = AiSettings(voice_enabled = False))
    pipeline._dialog = dialog
    pipeline._speaker = speaker

    mic, recorder = FakeMic(), FakeRecorder(has_speech = has_speech)
    transcriber, detector = FakeAudioTranscriber(transcripts), FakeDetector()

    pipeline._handle_wake_word(mic, recorder, transcriber, detector)
    return pipeline, mic, recorder, detector

def test_the_answer_is_spoken():
    speaker = FakeSpeaker()

    run_exchange(FakeDialog(), speaker)

    assert speaker.spoken == [ANSWER.text]

def test_a_missing_speaker_is_not_a_failure():
    pipeline, _, _, _ = run_exchange(FakeDialog(), speaker = None)

    assert pipeline.state is VoicePipelineState.LISTENING

def test_speaking_sets_the_speaking_state():
    seen: list[VoicePipelineState] = []

    class WatchingSpeaker(FakeSpeaker):
        def speak(self, text: str) -> bool:
            seen.append(pipeline.state)
            return super().speak(text)

    pipeline = VoicePipeline(settings = AiSettings(voice_enabled = False))
    pipeline._dialog = FakeDialog()
    pipeline._speaker = WatchingSpeaker()
    pipeline._handle_wake_word(
        FakeMic(), FakeRecorder(), FakeAudioTranscriber(), FakeDetector()
    )

    assert seen == [VoicePipelineState.SPEAKING]
    assert pipeline.state is VoicePipelineState.LISTENING

def test_a_question_is_followed_by_a_second_exchange_without_the_wake_word():
    dialog = FakeDialog(awaiting = [True, False])

    speaker = FakeSpeaker()

    _, mic, recorder, _ = run_exchange(
        dialog, speaker, transcripts = ["allitsd le a gepet", "igen"]
    )

    assert dialog.texts == ["allitsd le a gepet", "igen"]
    assert mic.prerolls == 1
    assert recorder.prerolls[0] is not None
    assert recorder.prerolls[1] is None
    assert len(speaker.spoken) == 2

def test_a_question_there_is_no_second_exchange():
    dialog = FakeDialog(awaiting = [False])

    _, mic, recorder, _ = run_exchange(dialog, FakeSpeaker())

    assert len(dialog.texts) == 1
    assert len(recorder.prerolls) == 1

def test_silence_ends_the_follow_up_window():
    dialog = FakeDialog(awaiting = [True, True, True])

    _, _, recorder, _ = run_exchange(dialog, FakeSpeaker(), has_speech = False)

    assert dialog.texts == []
    assert len(recorder.prerolls) == 1

def test_the_detector_is_reset_after_speaking():
    _, mic, _, detector = run_exchange(FakeDialog(), FakeSpeaker())

    assert detector.resets == 1
    assert mic.drains >= 2

def test_stop_closes_the_speaker():
    speaker = FakeSpeaker()
    pipeline = build_pipeline(FakeDialog())
    pipeline._speaker = speaker

    pipeline.stop()

    assert speaker.closed is True
    assert pipeline._speaker is None

def test_an_injected_dialog_is_not_closed_by_the_pipeline():
    dialog = FakeDialog()
    pipeline = VoicePipeline(settings = AiSettings(voice_enabled = False), dialog = dialog)

    pipeline.stop()

    assert dialog.closed is False
    assert pipeline._dialog is None

def test_a_self_built_dialog_is_still_closed():
    dialog = FakeDialog()
    pipeline = VoicePipeline(settings = AiSettings(voice_enabled = False))
    pipeline._dialog = dialog

    pipeline.stop()

    assert dialog.closed is True
def test_the_ring_buffer_is_cleared_before_listening_again():
    _, mic, _, _ = run_exchange(FakeDialog(), FakeSpeaker())

    assert mic.ring_buffer.clears == 1

def run_dictation(transcripts = None, has_speech = True):
    pipeline = VoicePipeline(settings = AiSettings(voice_enabled = False))

    mic, recorder = FakeMic(), FakeRecorder(has_speech = has_speech)
    transcriber, detector = FakeAudioTranscriber(transcripts), FakeDetector()

    pipeline._run_dictation(mic, recorder, transcriber, detector)
    return pipeline, mic, recorder, detector

def test_dict_gives_back_the_transcribed_text():
    pipeline, _, _, _ = run_dictation(["Nyisd meg a jegyzettombot"])

    assert pipeline._dictation_text == "Nyisd meg a jegyzettombot"

def test_the_dictation_not_answers_not_speaks():
    dialog, speaker = FakeDialog(), FakeSpeaker()
    pipeline = VoicePipeline(settings = AiSettings(voice_enabled = False))
    pipeline._dialog = dialog
    pipeline._speaker = speaker

    pipeline._run_dictation(FakeMic(), FakeRecorder(), FakeAudioTranscriber(["Szia"]), FakeDetector())

    assert dialog.texts == []
    assert speaker.spoken == []

def test_the_dictation_uses_no_speech():
    _, _, recorder, _ = run_dictation()

    assert recorder.prerolls == [None]

def test_the_silence_gives_an_empty_dictation():
    pipeline, _, _, _ = run_dictation(has_speech = False)

    assert pipeline._dictation_text == ""

def test_the_pipeline_listens_again_after_dictation():
    pipeline, mic, _, detector = run_dictation()

    assert pipeline.state is VoicePipelineState.LISTENING
    assert mic.ring_buffer.clears == 1
    assert detector.resets == 1

def test_dictation_refused_while_the_pipeline_busy():
    pipeline = VoicePipeline(settings = AiSettings(voice_enabled = False))
    pipeline._state = VoicePipelineState.SPEAKING

    assert pipeline.dictate(timeout_sec = 0.01) is None

def test_dictation_gives_up_when_nobody_picks_it_up():
    pipeline = VoicePipeline(settings = AiSettings(voice_enabled = False))
    pipeline._state = VoicePipelineState.LISTENING

    assert pipeline.dictate(timeout_sec = 0.01) is None
    assert not pipeline._dictation_requested.is_set()

class StoppableRecorder:
    def record(self, read_frame, preroll = None, should_stop = None) -> Utterance:
        cancel = should_stop is not None and should_stop()

        return Utterance(
            audio = np.zeros(16, dtype = np.int16),
            duration_sec = 1.0,
            end_reason = "cancel" if cancel else END_REASON_SILENCE,
        )

def test_cancel_dictation_give_no_text():
    pipeline = VoicePipeline(settings = AiSettings(voice_enabled = False))
    pipeline.cancel_dictation()

    pipeline._run_dictation(FakeMic(), StoppableRecorder(), FakeAudioTranscriber(["Szia"]), FakeDetector())

    assert pipeline._dictation_text == ""
    assert pipeline.state is VoicePipelineState.LISTENING

def test_new_dictation_clears_earlier_cancel():
    pipeline = VoicePipeline(settings = AiSettings(voice_enabled = False))
    pipeline._state = VoicePipelineState.LISTENING
    pipeline.cancel_dictation()

    pipeline.dictate(timeout_sec = 0.01)

    assert not pipeline._dictation_cancel.is_set()

def run_turns(dialog, transcripts) -> FakeAudioTranscriber:
    pipeline = VoicePipeline(settings = AiSettings(voice_enabled = False))
    pipeline._dialog = dialog
    pipeline._speaker = FakeSpeaker()
    transcriber = FakeAudioTranscriber(transcripts)

    pipeline._handle_wake_word(FakeMic(), FakeRecorder(), transcriber, FakeDetector())
    return transcriber

def test_first_turn_gets_no_prompt():
    transcriber = run_turns(FakeDialog(awaiting = [False]), ["allitas le a gepet"])

    assert transcriber.prompts == [None]

def test_confirmation_turn_gets_prompt():
    transcriber = run_turns(
        FakeDialog(awaiting = [True, False]), ["allitsd le a gepet", "igen"]
    )

    assert transcriber.prompts == [None, CONFIRM_PROMPT]

def test_the_dictation_gets_no_prompt():
    pipeline = VoicePipeline(settings = AiSettings(voice_enabled = False))
    transcriber = FakeAudioTranscriber(["nyisd meg a jegyzettombot"])

    pipeline._run_dictation(FakeMic(), FakeRecorder(), transcriber, FakeDetector())

    assert transcriber.prompts == [None]

class CountingDetector(FakeDetector):
    def __init__(self) -> None:
        super().__init__()
        self.frames = 0

    def process(self, frame):
        self.frames += 1
        return None

class StoppingMic(FakeMic):
    def __init__(self, pipeline: VoicePipeline) -> None:
        super().__init__()
        self._pipeline = pipeline
        self.frames = 0

    def start(self) -> None:
        pass

    def read(self, timeout: float = 1.0):
        self.frames += 1
        if self.frames == 3:
            self._pipeline._stop_event.set()
        return np.zeros(8, dtype = np.int16)

def run_loop(paused: bool) -> tuple[CountingDetector, StoppingMic]:
    pipeline = VoicePipeline(settings = AiSettings(voice_enabled = False))
    detector, mic = CountingDetector(), StoppingMic(pipeline)
    pipeline._build_components = lambda: (
        detector, FakeRecorder(), FakeAudioTranscriber(), mic, FakeDialog(), None
    )
    if paused:
        pipeline.pause_wake_word(True)

    pipeline._run()
    return detector, mic

def test_paused_wake_word_not_listened():
    detector, mic = run_loop(paused = True)

    assert mic.frames == 3
    assert detector.frames == 0

def test_without_pause_every_frame_reaches_detector():
    detector, mic = run_loop(paused = False)

    assert mic.frames == 3
    assert detector.frames == 3

def test_pause_can_be_lifted():
    pipeline = VoicePipeline(settings = AiSettings(voice_enabled = False))

    pipeline.pause_wake_word(True)
    pipeline.pause_wake_word(False)

    assert pipeline.wake_word_paused is False

def test_an_unrenewed_pause_expires_itself():
    pipeline = VoicePipeline(settings = AiSettings(voice_enabled = False))
    pipeline.pause_wake_word(True)

    pipeline._wake_word_paused_until = time.monotonic() - 1.0

    assert pipeline.wake_word_paused is False