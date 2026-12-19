// SPDX-License-Identifier: Apache-2.0
package local.xt2575.probe;

import android.app.Instrumentation;
import android.media.MediaCodec;
import android.media.MediaCodecInfo;
import android.media.MediaFormat;
import android.os.Bundle;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyInfo;
import android.security.keystore.KeyProperties;
import java.nio.ByteBuffer;
import java.security.KeyStore;
import java.util.Arrays;
import java.util.UUID;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.SecretKeyFactory;

public final class Probe extends Instrumentation {
    private static final int WIDTH = 640;
    private static final int HEIGHT = 480;
    private static final int FRAME_BYTES = WIDTH * HEIGHT * 3 / 2;
    private static final int TIMEOUT_US = 1000000;

    @Override public void onCreate(Bundle args) {
        super.onCreate(args);
        start();
    }

    private int keyLevel() throws Exception {
        KeyStore store = KeyStore.getInstance("AndroidKeyStore");
        store.load(null);
        String alias = UUID.randomUUID().toString();
        KeyGenerator generator = KeyGenerator.getInstance("AES", "AndroidKeyStore");
        generator.init(new KeyGenParameterSpec.Builder(alias, KeyProperties.PURPOSE_ENCRYPT)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).build());
        try {
            SecretKey key = generator.generateKey();
            SecretKeyFactory factory = SecretKeyFactory.getInstance("AES", "AndroidKeyStore");
            return ((KeyInfo) factory.getKeySpec(key, KeyInfo.class)).getSecurityLevel();
        } finally {
            store.deleteEntry(alias);
        }
    }

    private void submit(MediaCodec codec, byte[] frame) {
        int input = codec.dequeueInputBuffer(TIMEOUT_US);
        if (input < 0) throw new IllegalStateException("input timeout");
        codec.getInputBuffer(input).put(frame);
        codec.queueInputBuffer(input, 0, frame.length, 100000, MediaCodec.BUFFER_FLAG_END_OF_STREAM);
    }

    private byte[] read(MediaCodec codec) {
        MediaCodec.BufferInfo info = new MediaCodec.BufferInfo();
        for (int attempt = 0; attempt < 8; attempt++) {
            int index = codec.dequeueOutputBuffer(info, TIMEOUT_US);
            if (index < 0) continue;
            try {
                if (info.size > 0 && (info.flags & MediaCodec.BUFFER_FLAG_CODEC_CONFIG) == 0) {
                    ByteBuffer data = codec.getOutputBuffer(index);
                    byte[] out = new byte[info.size];
                    data.get(out);
                    return out;
                }
            } finally {
                codec.releaseOutputBuffer(index, false);
            }
        }
        throw new IllegalStateException("output timeout");
    }

    private String roundTrip(String mime) throws Exception {
        MediaFormat format = MediaFormat.createVideoFormat(mime, WIDTH, HEIGHT);
        format.setInteger(MediaFormat.KEY_COLOR_FORMAT,
                MediaCodecInfo.CodecCapabilities.COLOR_FormatYUV420Flexible);
        format.setInteger(MediaFormat.KEY_BIT_RATE, 2000000);
        format.setInteger(MediaFormat.KEY_FRAME_RATE, 30);
        format.setInteger(MediaFormat.KEY_I_FRAME_INTERVAL, 1);
        MediaCodec encoder = MediaCodec.createEncoderByType(mime);
        String name = encoder.getName();
        byte[] compressed;
        MediaFormat encoded;
        try {
            encoder.configure(format, null, null, MediaCodec.CONFIGURE_FLAG_ENCODE);
            encoder.start();
            byte[] frame = new byte[FRAME_BYTES];
            Arrays.fill(frame, (byte) 128);
            submit(encoder, frame);
            compressed = read(encoder);
            encoded = encoder.getOutputFormat();
        } finally {
            encoder.release();
        }
        return name + " -> " + decode(mime, encoded, compressed);
    }

    private String decode(String mime, MediaFormat encoded, byte[] compressed) throws Exception {
        MediaCodec decoder = MediaCodec.createDecoderByType(mime);
        try {
            decoder.configure(encoded, null, null, 0);
            decoder.start();
            submit(decoder, compressed);
            byte[] result = read(decoder);
            int pixels = encoded.getInteger(MediaFormat.KEY_WIDTH) * encoded.getInteger(MediaFormat.KEY_HEIGHT);
            if (result.length < pixels * 3 / 2 || Math.abs((result[0] & 255) - 128) > 10) {
                throw new IllegalStateException("unexpected decoded frame");
            }
            return decoder.getName() + (decoder.getCodecInfo().isHardwareAccelerated() ? " HW" : " SW");
        } finally {
            decoder.release();
        }
    }

    private void testSample(Bundle result, String mime, String file) {
        try (java.io.InputStream input = getContext().getAssets().open(file)) {
            byte[] data = input.readAllBytes();
            if (file.endsWith(".ivf")) data = Arrays.copyOfRange(data, 44, data.length);
            result.putString(mime, decode(mime, MediaFormat.createVideoFormat(mime, 352, 288), data));
        } catch (Exception e) {
            result.putString(mime, e.getClass().getSimpleName());
        }
    }

    @Override public void onStart() {
        Bundle result = new Bundle();
        try {
            result.putInt("securityLevel", keyLevel());
        } catch (Exception e) {
            result.putString("keyError", e.getClass().getSimpleName());
        }
        testSample(result, "video/x-vnd.on2.vp9", "vp9.ivf");
        for (String mime : new String[]{"video/avc", "video/hevc", "video/x-vnd.on2.vp8"}) {
            try {
                result.putString(mime, roundTrip(mime));
            } catch (Exception e) {
                result.putString(mime, e.getClass().getSimpleName());
            }
        }
        testSample(result, "video/3gpp", "h263.frame");
        testSample(result, "video/mp4v-es", "m4v.frame");
        testSample(result, "video/av01", "av1.ivf");
        finish(-1, result);
    }
}
