using System;
using System.IO;
using System.Net;
using System.Net.Sockets;
using UnityEngine;
using UnityEngine.XR;

namespace EarthWings.Bridge
{
    // Prototipo da importare manualmente in una scena di diagnostica.
    // Nessuna trasmissione per impostazione predefinita.
    public sealed class QuestPoseSender : MonoBehaviour
    {
        public bool enableSending = false;
        public string receiverIPv4 = "";
        [Range(1, 65535)] public int receiverPort = 47779;
        [Range(1, 2)] public int headsetId = 1;
        [Range(10, 90)] public int rateHz = 60;
        UdpClient client;
        IPEndPoint destination;
        MemoryStream stream;
        BinaryWriter writer;
        uint sequence;
        double nextSend;
        bool sending;

        void OnEnable()
        {
            if (!enableSending) return;
            if (!IPAddress.TryParse(receiverIPv4, out var address) ||
                address.AddressFamily != AddressFamily.InterNetwork ||
                IPAddress.Any.Equals(address) || IPAddress.Broadcast.Equals(address) ||
                receiverPort < 1 || receiverPort > 65535 || headsetId < 1 || headsetId > 2)
            {
                Debug.LogError("Earth Wings Bridge: indirizzo, porta o ID non validi.");
                return;
            }
            try
            {
                destination = new IPEndPoint(address, receiverPort);
                client = new UdpClient(AddressFamily.InterNetwork);
                stream = new MemoryStream(104);
                writer = new BinaryWriter(stream);
                nextSend = 0;
                sequence = 0;
                sending = true;
            }
            catch (Exception ex) { Debug.LogWarning("Earth Wings Bridge: " + ex.Message); StopSending(); }
        }

        static bool GetPose(XRNode node, out Vector3 position, out Quaternion rotation)
        {
            position = Vector3.zero; rotation = Quaternion.identity;
            var device = InputDevices.GetDeviceAtXRNode(node);
            if (!device.isValid ||
                !device.TryGetFeatureValue(CommonUsages.isTracked, out bool tracked) || !tracked ||
                !device.TryGetFeatureValue(CommonUsages.devicePosition, out var p) ||
                !device.TryGetFeatureValue(CommonUsages.deviceRotation, out var q))
                return false;
            position = p; rotation = q;
            return true;
        }

        void WritePose(Vector3 p, Quaternion q)
        {
            writer.Write(p.x); writer.Write(p.y); writer.Write(p.z);
            writer.Write(q.x); writer.Write(q.y); writer.Write(q.z); writer.Write(q.w);
        }

        void LateUpdate()
        {
            if (!sending) return;
            if (!enableSending || !Application.isFocused) { StopSending(); return; }
            double now = Time.realtimeSinceStartupAsDouble;
            if (now < nextSend) return;
            nextSend = now + 1.0 / Mathf.Clamp(rateHz, 10, 90);
            bool head = GetPose(XRNode.Head, out var hp, out var hq);
            if (!head) head = GetPose(XRNode.CenterEye, out hp, out hq);
            bool left = GetPose(XRNode.LeftHand, out var lp, out var lq);
            bool right = GetPose(XRNode.RightHand, out var rp, out var rq);
            try
            {
                stream.Position = 0;
                writer.Write((byte)'E'); writer.Write((byte)'W'); writer.Write((byte)'B'); writer.Write((byte)'1');
                writer.Write((byte)1); writer.Write((byte)headsetId);
                writer.Write((byte)((head ? 1 : 0) | (left ? 2 : 0) | (right ? 4 : 0)));
                writer.Write((byte)0);
                writer.Write(sequence++);
                writer.Write((ulong)(now * 1000.0));
                WritePose(hp, hq); WritePose(lp, lq); WritePose(rp, rq);
                if (stream.Position != 104) throw new InvalidOperationException("Dimensione pacchetto errata");
                client.Send(stream.GetBuffer(), 104, destination);
            }
            catch (Exception ex)
            {
                Debug.LogWarning("Earth Wings Bridge: trasmissione interrotta: " + ex.Message);
                StopSending();
            }
        }

        void OnApplicationPause(bool paused) { if (paused) StopSending(); }
        void OnApplicationFocus(bool focused) { if (!focused) StopSending(); }
        void OnDisable() => StopSending();

        void StopSending()
        {
            sending = false;
            client?.Dispose(); client = null;
            writer?.Dispose(); writer = null;
            stream?.Dispose(); stream = null;
        }
    }
}
