using System.Collections;
using NUnit.Framework;
using UnityEngine;
using UnityEngine.TestTools;

namespace Walk2World.Tests
{
    public class DoorTests
    {
        [UnityTest]
        public IEnumerator LockAndHinge()
        {
            var go = new GameObject("Hinge test");
            try
            {
                var door = go.AddComponent<DoorInteractable>();
                door.Configure(new Opening { locked=true, interactable=true, signed_angle_deg=90 });
                yield return null;
                door.Toggle();
                Assert.IsFalse(door.open);
                door.locked=false;
                door.Toggle();
                yield return new WaitForSeconds(.65f);
                Assert.Less(Quaternion.Angle(go.transform.localRotation,Quaternion.Euler(0,-90,0)),.5f);
                Assert.AreEqual(Vector3.zero,go.transform.localPosition);
            }
            finally { Object.Destroy(go); }
        }

        [UnityTest]
        public IEnumerator SlidingDoorStartsOpen()
        {
            var go = new GameObject("Slide test");
            try
            {
                var door = go.AddComponent<DoorInteractable>();
                door.Configure(new Opening { mechanism="sliding", initial_state="open", interactable=true, width_m=.8f });
                yield return null;
                Assert.AreEqual(.8f,go.transform.localPosition.x,.001f);
                door.Toggle();
                yield return new WaitForSeconds(.65f);
                Assert.AreEqual(0,go.transform.localPosition.x,.001f);
            }
            finally { Object.Destroy(go); }
        }
    }
}
