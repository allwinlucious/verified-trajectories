"""What an error says."""
import motion

request = dict(current=(0, 0, 0), target=(1, 3, 0), v_max=2, a_max=5, j_max=10)
try:
    motion.plan(**request)
except motion.InvalidInput as error:          # every error of the library is a motion.Error
    print(error)
    print(f"rule {error.reason.rule}: {error.reason.text}, {error.reason.value}")
try:
    motion.plan((0, 0, 0), (1, 0, 0), v_max=0, a_max=5, j_max=10)
except motion.NoMotion as error:
    print(error)

request["target"] = (1, 2, 0)                  # arrive at the speed limit, not past it
print(f"check: {'refused' if motion.check(**request) else 'accepted'}, {motion.plan(**request).duration:.3f} s")
