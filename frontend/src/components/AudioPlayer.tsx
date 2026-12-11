import React, { useState, useRef, useCallback, useEffect } from 'react';
import { Button, Space, Typography, List, Tag } from 'antd';
import {
  PlayCircleOutlined,
  PauseCircleOutlined,
  SoundOutlined,
  LinkOutlined,
} from '@ant-design/icons';

const { Text, Title } = Typography;

interface TranscriptLine {
  time: number;
  text: string;
  sourceDocId?: number;
  sourcePage?: number;
}

interface AudioPlayerProps {
  audioUrl: string;
  title: string;
  duration?: number;
  transcript?: TranscriptLine[];
  onSourceClick?: (docId: number, page?: number) => void;
}

const formatTime = (seconds: number): string => {
  const mins = Math.floor(seconds / 60);
  const secs = Math.floor(seconds % 60);
  return `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
};

const AudioPlayer: React.FC<AudioPlayerProps> = ({
  audioUrl,
  title,
  duration,
  transcript,
  onSourceClick,
}) => {
  const [isPlaying, setIsPlaying] = useState(false);
  const [currentTime, setCurrentTime] = useState(0);
  const [audioDuration, setAudioDuration] = useState(0);
  const [playbackRate, setPlaybackRate] = useState(1);
  const audioRef = useRef<HTMLAudioElement>(null);
  const transcriptRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    setIsPlaying(false);
    setCurrentTime(0);
    setAudioDuration(duration || 0);
  }, [audioUrl, duration]);

  const togglePlay = useCallback(() => {
    if (!audioRef.current) return;
    if (isPlaying) {
      audioRef.current.pause();
    } else {
      audioRef.current.play();
    }
    setIsPlaying(!isPlaying);
  }, [isPlaying]);

  const handleTimeUpdate = useCallback(() => {
    if (audioRef.current) {
      setCurrentTime(audioRef.current.currentTime);
    }
  }, []);

  const handleLoadedMetadata = useCallback(() => {
    if (audioRef.current) {
      setAudioDuration(audioRef.current.duration);
    }
  }, []);

  const handleEnded = useCallback(() => {
    setIsPlaying(false);
    setCurrentTime(0);
  }, []);

  const handleSeek = useCallback((e: React.ChangeEvent<HTMLInputElement>) => {
    const time = parseFloat(e.target.value);
    setCurrentTime(time);
    if (audioRef.current) {
      audioRef.current.currentTime = time;
    }
  }, []);

  const changePlaybackRate = useCallback(() => {
    const rates = [0.5, 0.75, 1, 1.25, 1.5, 2];
    const currentIndex = rates.indexOf(playbackRate);
    const nextRate = rates[(currentIndex + 1) % rates.length];
    setPlaybackRate(nextRate);
    if (audioRef.current) {
      audioRef.current.playbackRate = nextRate;
    }
  }, [playbackRate]);

  const jumpToTime = useCallback((time: number) => {
    if (audioRef.current) {
      audioRef.current.currentTime = time;
      if (!isPlaying) {
        audioRef.current.play();
        setIsPlaying(true);
      }
    }
  }, [isPlaying]);

  // Auto-scroll transcript to current position
  useEffect(() => {
    if (transcript && transcriptRef.current) {
      const activeIndex = transcript.findIndex(
        (line, i) =>
          line.time <= currentTime &&
          (i === transcript.length - 1 || transcript[i + 1].time > currentTime)
      );
      if (activeIndex > 0) {
        const activeEl = transcriptRef.current.querySelector(`[data-index="${activeIndex}"]`);
        activeEl?.scrollIntoView({ behavior: 'smooth', block: 'center' });
      }
    }
  }, [currentTime, transcript]);

  const activeTranscriptIndex = transcript?.findIndex(
    (line, i) =>
      line.time <= currentTime &&
      (i === transcript.length - 1 || transcript[i + 1].time > currentTime)
  ) ?? -1;

  if (!audioUrl) {
    return (
      <div className="text-center! p-10! [color:#999]!">
        <SoundOutlined className="[font-size:48px]! mb-4! block!" />
        <Text type="secondary">选择或生成音频概览</Text>
      </div>
    );
  }

  return (
    <div className="h-full! flex! flex-col!">
      <div className="p-3! [border-bottom:1px_solid_#f0f0f0]!">
        <Title level={5} className="m-0!">{title}</Title>
      </div>

      {/* Audio controls */}
      <div className="[padding:16px_12px]! [border-bottom:1px_solid_#f0f0f0]!">
        <audio
          ref={audioRef}
          src={audioUrl}
          onTimeUpdate={handleTimeUpdate}
          onLoadedMetadata={handleLoadedMetadata}
          onEnded={handleEnded}
        />

        <div className="mb-3!">
          <input
            type="range"
            min={0}
            max={audioDuration || 100}
            value={currentTime}
            onChange={handleSeek}
            className="w-full! [cursor:pointer]!"
          />
          <div className="flex! justify-between!">
            <Text type="secondary" className="text-xs!">{formatTime(currentTime)}</Text>
            <Text type="secondary" className="text-xs!">
              {formatTime(audioDuration || duration || 0)}
            </Text>
          </div>
        </div>

        <Space className="w-full! justify-center! flex!">
          <Button
            icon={isPlaying ? <PauseCircleOutlined /> : <PlayCircleOutlined />}
            size="large"
            type="primary"
            onClick={togglePlay}
          />
          <Button size="small" onClick={changePlaybackRate}>
            {playbackRate}x
          </Button>
        </Space>
      </div>

      {/* Transcript */}
      {transcript && transcript.length > 0 && (
        <div ref={transcriptRef} className="flex-1! overflow-auto! p-2!">
          <List
            dataSource={transcript}
            renderItem={(line, index) => {
              const isActive = index === activeTranscriptIndex;
              return (
                <div
                  data-index={index}
                  className={`${isActive ? 'aikg-list-item aikg-list-item--selected' : 'aikg-list-item'} [border-bottom:none]! [border-radius:4px]! [margin-bottom:2px]! [padding:6px_8px]!`}
                  onClick={() => jumpToTime(line.time)}
                >
                  <Space>
                    <Tag color={isActive ? 'blue' : 'default'} className="[font-size:11px]! m-0!">
                      {formatTime(line.time)}
                    </Tag>
                    <Text className="text-sm!">{line.text}</Text>
                    {line.sourceDocId && (
                      <Button
                        size="small"
                        type="link"
                        icon={<LinkOutlined />}
                        onClick={(e) => {
                          e.stopPropagation();
                          onSourceClick?.(line.sourceDocId!, line.sourcePage);
                        }}
                      >
                        跳转来源
                      </Button>
                    )}
                  </Space>
                </div>
              );
            }}
          />
        </div>
      )}
    </div>
  );
};

export default AudioPlayer;
