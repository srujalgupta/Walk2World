using UnityEngine;

namespace Walk2World
{
    public sealed class DoorInteractable : MonoBehaviour
    {
        public bool locked, interactable, open;
        public float angle, slide;
        [SerializeField] Quaternion closedRotation;
        [SerializeField] Vector3 closedPosition;
        float amount;

        public void Configure(Opening door)
        {
            closedRotation = transform.localRotation;
            closedPosition = transform.localPosition;
            locked = door.locked;
            interactable = door.interactable;
            open = door.initial_state == "open";
            slide = door.mechanism == "sliding" ? door.width_m : 0;
            angle = slide > 0 ? 0 : -door.signed_angle_deg;
        }

        void Start() { amount = open ? 1 : 0; Apply(); }
        public void Toggle() { if (!locked && interactable) open = !open; }
        void Update()
        {
            float next = Mathf.MoveTowards(amount, open ? 1 : 0, 2 * Time.deltaTime);
            if (next == amount) return;
            amount = next;
            Apply();
        }
        void Apply()
        {
            transform.localRotation = closedRotation * Quaternion.AngleAxis(angle * amount, Vector3.up);
            transform.localPosition = closedPosition + closedRotation * Vector3.right * (slide * amount);
        }
    }
}
