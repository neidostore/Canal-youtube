# Si el detector no encuentra cara (personajes de fruta), usa puntos dados a mano:
# LS_PUNTOS="xCejaIzq,yCejaIzq,xCejaDer,yCejaDer,xNariz,yNariz" (o un JSON por fotograma en LS_PUNTOS_ARCHIVO)
p = "/content/LatentSync/latentsync/utils/image_processor.py"
s = open(p).read()
if "LS_PUNTOS" not in s:
    s = s.replace('''        bbox, landmark_2d_106 = self.face_detector(image)
        if bbox is None:
            raise RuntimeError("Face not detected")

        pt_left_eye = np.mean(landmark_2d_106[[43, 48, 49, 51, 50]], axis=0)  # left eyebrow center
        pt_right_eye = np.mean(landmark_2d_106[101:106], axis=0)  # right eyebrow center
        pt_nose = np.mean(landmark_2d_106[[74, 77, 83, 86]], axis=0)  # nose center

        landmarks3 = np.round([pt_left_eye, pt_right_eye, pt_nose])
''', '''        import os, json
        self._n = getattr(self, "_n", -1) + 1
        if os.environ.get("LS_PUNTOS_ARCHIVO"):
            tabla = json.load(open(os.environ["LS_PUNTOS_ARCHIVO"]))
            v = tabla[min(self._n, len(tabla) - 1)]
            landmarks3 = np.round(np.array(v, dtype=float).reshape(3, 2))
        elif os.environ.get("LS_PUNTOS"):
            landmarks3 = np.round(np.array([float(x) for x in os.environ["LS_PUNTOS"].split(",")]).reshape(3, 2))
        else:
            bbox, landmark_2d_106 = self.face_detector(image)
            if bbox is None:
                raise RuntimeError("Face not detected")
            pt_left_eye = np.mean(landmark_2d_106[[43, 48, 49, 51, 50]], axis=0)  # left eyebrow center
            pt_right_eye = np.mean(landmark_2d_106[101:106], axis=0)  # right eyebrow center
            pt_nose = np.mean(landmark_2d_106[[74, 77, 83, 86]], axis=0)  # nose center
            landmarks3 = np.round([pt_left_eye, pt_right_eye, pt_nose])
''')
    open(p, "w").write(s); print("parcheado")
