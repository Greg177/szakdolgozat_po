import { useEffect } from "react";
import type { RefObject } from "react";

const FFT_SIZE = 512;
const LEVEL_GAIN = 1.8;
const SMOOTHING = 0.15;
const MAX_AMP = 1;

export function useMicLevel(targetRef: RefObject<HTMLElement | null>) {
    useEffect(() => {
        let animationId = 0;
        let audioContext: AudioContext | null = null;
        let stream: MediaStream | null = null;
        let smoothed = 0;
        let cancelled = false;

        async function start() {
            stream = await navigator.mediaDevices.getUserMedia({ audio: true });
            if (cancelled) {
                stream.getTracks().forEach((track) => track.stop());
                return;
            }

            audioContext = new AudioContext();
            const source = audioContext.createMediaStreamSource(stream);
            const analyzer = audioContext.createAnalyser();
            analyzer.fftSize = FFT_SIZE;
            source.connect(analyzer);

            const samples = new Uint8Array(analyzer.fftSize);

            const trick = () => {
                analyzer.getByteTimeDomainData(samples);

                let sumOfSquares = 0;
                for (let i = 0; i < samples.length; i += 1) {
                    const deviation = (samples[i] - 128) / 128;
                    sumOfSquares += deviation * deviation;
                }
                const rms = Math.sqrt(sumOfSquares / samples.length);
                const level = Math.min(rms * LEVEL_GAIN, MAX_AMP);

                smoothed += (level - smoothed) * SMOOTHING;
                targetRef.current?.style.setProperty('--mic', smoothed.toFixed(3));

                animationId = requestAnimationFrame(trick);
            };

            trick();
        }

        start().catch(() => undefined);

        return () => {
            cancelled = true;
            cancelAnimationFrame(animationId);
            stream?.getTracks().forEach((track) => track.stop());
            audioContext?.close();
        };
    }, [targetRef]);
}