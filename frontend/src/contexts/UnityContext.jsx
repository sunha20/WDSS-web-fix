import React, { createContext, useContext, useState } from 'react';
import client from "../api/client.js";

const UnityContext = createContext();

export const useUnity = () => {
  const context = useContext(UnityContext);
  if (!context) {
    throw new Error('useUnity must be used within UnityProvider');
  }
  return context;
};

export const UnityProvider = ({ children }) => {
  const [isUnityVisible, setIsUnityVisible] = useState(false);
  const [currentSession, setCurrentSession] = useState(null);

  const showUnity = (gcsUrl, sessionId) => {
    setIsUnityVisible(true);

    if (gcsUrl && sessionId) {
      setCurrentSession({ gcsUrl, sessionId });
    }

    setTimeout(() => {
      const iframe = document.querySelector('iframe');
      const unityInstance = iframe?.contentWindow?.unityInstance;

      if (unityInstance && gcsUrl) {
        unityInstance.SendMessage('Simulator_Helper', 'SetGCSUrl', gcsUrl);
        console.log('Unity에 GCS URL 전달:', gcsUrl);

        // 성공 시에만 포커스
        setTimeout(() => {
          const canvas = iframe.contentDocument?.querySelector('#unity-canvas');
          if (canvas) {
            canvas.focus();
          }
        }, 200);
      } else {
        // 실패 처리
        console.error('Unity 인스턴스를 찾을 수 없습니다');
        alert('Unity 초기화 실패. 페이지를 새로고침 후 다시 시도해주세요.');

        // 세션 정리
        if (sessionId) {
          client.post('/gcs/session/end', { session_id: sessionId })
            .catch(err => console.error('세션 해제 실패:', err));
        }

        setCurrentSession(null);
        setIsUnityVisible(false);
      }
    }, 3000);
  };
  
  const hideUnity = async () => {
    // Unity 종료 신호
    try {
      const iframe = document.querySelector('iframe');
      const unityInstance = iframe?.contentWindow?.unityInstance;

      if (unityInstance) {
       unityInstance.SendMessage('Simulator_Helper', 'CloseConnection', '');
        console.log('Unity에 종료 신호 전송');
      } else {
        console.log('unityInstance 못 찾음');
      }
    } catch (error) {
      console.error('Unity 종료 신호 전송 실패:', error);
    }

    // GCS 세션 종료
    if (currentSession?.sessionId) {
      try {
        await client.post('/gcs/session/end', {
          session_id: currentSession.sessionId
        });
        console.log('✅ GCS 세션 종료:', currentSession.sessionId);
      } catch (error) {
        console.error('세션 종료 실패:', error);
      }
      setCurrentSession(null);
    }

    setIsUnityVisible(false);
  };

  const sendTestData = async () => {
    try {
        const response = await client.post('/ws/test/broadcast', {});
        console.log('요청 성공:', response.data);
      } catch (error) {
        console.error('요청 실패:', error);
      }
  };

  const value = {
    isUnityVisible,
    showUnity,
    hideUnity,
    sendTestData,
    currentSession,
  };

  return (
    <UnityContext.Provider value={value}>
      {children}
    </UnityContext.Provider>
  );
};
