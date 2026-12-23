using UnityEngine;
using UnityEngine.InputSystem;

namespace Walk2World
{
    [RequireComponent(typeof(CharacterController))]
    public sealed class PlayerController : MonoBehaviour
    {
        public Transform eyes;
        public float speed = 2.5f, sensitivity = .12f;
        CharacterController motor;
        float pitch, vertical;
        Vector3 spawn;
        void Start()
        {
            motor = GetComponent<CharacterController>();
            spawn = transform.position;
            Cursor.lockState = CursorLockMode.Locked;
        }
        void OnDisable() { Cursor.lockState = CursorLockMode.None; }
        void Update()
        {
            var keys = Keyboard.current;
            var mouse = Mouse.current;
            if (keys == null || mouse == null) return;
            if (keys.escapeKey.wasPressedThisFrame) Cursor.lockState = CursorLockMode.None;
            if (mouse.leftButton.wasPressedThisFrame) Cursor.lockState = CursorLockMode.Locked;
            if (Cursor.lockState != CursorLockMode.Locked) return;
            var delta = mouse.delta.ReadValue() * sensitivity;
            transform.Rotate(0, delta.x, 0);
            pitch = Mathf.Clamp(pitch - delta.y, -85, 85);
            eyes.localRotation = Quaternion.Euler(pitch, 0, 0);
            var input = new Vector3(keys.dKey.ReadValue() - keys.aKey.ReadValue(), 0,
                                    keys.wKey.ReadValue() - keys.sKey.ReadValue());
            vertical = motor.isGrounded ? -2 : vertical + Physics.gravity.y * Time.deltaTime;
            motor.Move((transform.TransformDirection(input.normalized) * speed + Vector3.up * vertical) * Time.deltaTime);
            if (keys.eKey.wasPressedThisFrame && Physics.Raycast(eyes.position, eyes.forward, out var hit, 2))
                hit.collider.GetComponentInParent<DoorInteractable>()?.Toggle();
            if (transform.position.y < spawn.y - 3)
            {
                motor.enabled = false;
                transform.position = spawn;
                motor.enabled = true;
                vertical = 0;
            }
        }
    }
}
