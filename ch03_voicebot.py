# 코드 최상단에 추가
try:
    import audioop
except ImportError:
    import audioop_lpm as audioop
    import sys
    sys.modules['audioop'] = audioop

import streamlit as st
from openai import OpenAI
from audiorecorder import audiorecorder
import os
from datetime import datetime
import numpy as np
from gtts import gTTS
import base64

#### 기능 구현 함수 ####

# 1. STT: 음성을 텍스트로 변환
def STT(client, audio):
    filename = "input.mp3"
    audio.export(filename, format="mp3") # audiorecorder 객체의 export 메서드 사용
    
    with open(filename, "rb") as audio_file:
        # 최신 Whisper API 호출 방식
        transcript = client.audio.transcriptions.create(
            model="whisper-1", 
            file=audio_file
        )
    
    os.remove(filename)
    return transcript.text

# 2. GPT: 답변 얻기
def ask_gpt(client, messages, model):
    response = client.chat.completions.create(
        model=model, 
        messages=messages
    )
    return response.choices[0].message.content

# 3. TTS: 텍스트를 음성으로 변환 및 재생
def TTS(response_text):
    filename = "output.mp3"
    tts = gTTS(text=response_text, lang="ko")
    tts.save(filename)

    with open(filename, "rb") as f:
        data = f.read()
        b64 = base64.b64encode(data).decode()
        # 오토플레이를 위한 HTML 태그
        md = f"""
            <audio autoplay="True">
            <source src="data:audio/mp3;base64,{b64}" type="audio/mp3">
            </audio>
            """
        st.markdown(md, unsafe_allow_html=True)
    os.remove(filename)

#### 메인 함수 ####
def main():
    st.set_page_config(page_title="음성 비서 프로그램", layout="wide")

    # 세션 상태 초기화
    if "chat" not in st.session_state:
        st.session_state["chat"] = []
    if "messages" not in st.session_state:
        st.session_state["messages"] = [{"role": "system", "content": "You are a thoughtful assistant. Respond in Korean under 50 words."}]
    if "check_audio" not in st.session_state:
        st.session_state["check_audio"] = []

    st.header("🎙️ AI 음성 비서 프로그램")
    st.markdown("---")

    # 사이드바: API 키 및 모델 설정
    with st.sidebar:
        api_key = st.text_input(label="OPENAI_API 키", placeholder="sk-...", type="password")
        st.markdown("---")
        model = st.radio(label="GPT 모델", options=["gpt-4o", "gpt-3.5-turbo"], index=0)
        
        if st.button(label="대화 초기화"):
            st.session_state["chat"] = []
            st.session_state["messages"] = [{"role": "system", "content": "You are a thoughtful assistant. Respond in Korean under 50 words."}]
            st.rerun()

    # API 키가 없으면 경고 메시지 출력 후 중단
    if not api_key:
        st.info("사이드바에 OpenAI API 키를 입력해 주세요.")
        return

    client = OpenAI(api_key=api_key)

    # UI 레이아웃
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("질문하기")
        audio = audiorecorder("클릭하여 녹음 시작", "녹음 중... (다시 클릭 시 종료)")

        # 새로운 녹음이 발생했을 때만 실행
        if len(audio) > 0 and not np.array_equal(audio, st.session_state["check_audio"]):
            st.audio(audio.tobytes())
            
            # 1. STT 실행
            with st.spinner("음성을 텍스트로 변환 중..."):
                question = STT(client, audio)
            
            # 2. 질문 저장
            now = datetime.now().strftime("%H:%M")
            st.session_state["chat"].append(("user", now, question))
            st.session_state["messages"].append({"role": "user", "content": question})
            st.session_state["check_audio"] = audio
            
            # 3. GPT 답변 및 TTS 실행 (메커니즘 상 col2에서 바로 보여주기 위해 flag 사용 가능하나 직관적으로 처리)
            with st.spinner("답변 생성 중..."):
                response = ask_gpt(client, st.session_state["messages"], model)
            
            st.session_state["messages"].append({"role": "assistant", "content": response})
            st.session_state["chat"].append(("bot", now, response))
            
            # TTS 호출
            TTS(response)

    with col2:
        st.subheader("대화 내용")
        for sender, time, message in st.session_state["chat"]:
            if sender == "user":
                st.write(f'<div style="display:flex;align-items:center;"><div style="background-color:#007AFF;color:white;border-radius:12px;padding:8px 12px;margin-right:8px;">{message}</div><div style="font-size:0.8rem;color:gray;">{time}</div></div>', unsafe_allow_html=True)
            else:
                st.write(f'<div style="display:flex;align-items:center;justify-content:flex-end;"><div style="font-size:0.8rem;color:gray;">{time}</div><div style="background-color:lightgray;border-radius:12px;padding:8px 12px;margin-left:8px;">{message}</div></div>', unsafe_allow_html=True)
            st.write("")

if __name__ == "__main__":
    main()