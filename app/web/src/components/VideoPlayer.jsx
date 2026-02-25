export default function VideoPlayer({ src, videoRef }) {
  return (
    <div className="bg-white rounded-2xl p-3 shadow-sm">
      <video
        ref={videoRef}
        className="w-full rounded-xl"
        controls
        preload="metadata"
        playsInline
        src={src || undefined}
      />
    </div>
  );
}