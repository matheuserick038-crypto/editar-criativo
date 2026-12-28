# Grava o som interno do computador (WASAPI loopback). Uso: python gravar_som_interno.py saida.wav segundos   (pip install pyaudiowpatch)
import sys,wave,time,pyaudiowpatch as p
a=p.PyAudio();d=a.get_default_wasapi_loopback();r=int(d['defaultSampleRate']);c=d['maxInputChannels']
w=wave.open(sys.argv[1],'wb');w.setnchannels(c);w.setsampwidth(2);w.setframerate(r)
def cb(b,n,t,s):
    w.writeframes(b);return(None,p.paContinue)
s=a.open(format=p.paInt16,channels=c,rate=r,input=True,input_device_index=d['index'],frames_per_buffer=2048,stream_callback=cb)
print('gravando',flush=True);time.sleep(float(sys.argv[2]));s.stop_stream();s.close();w.close();a.terminate();print('fim')
