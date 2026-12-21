"""Read prepared terrain from the Hub without writing dataset files to disk."""

import copy
import io
import json
import struct
from contextlib import contextmanager
from http.client import HTTPException
from urllib.error import HTTPError
from urllib.parse import quote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

import numpy as np


class HubReadError(RuntimeError):
    def __init__(self, message, reason):
        self.reason = reason
        super().__init__(message)


class HubRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        redirected = super().redirect_request(req, fp, code, msg, headers, newurl)
        if redirected is not None and urlsplit(req.full_url)[:2] == urlsplit(newurl)[:2]:
            if token := req.get_header("Authorization"):
                redirected.add_unredirected_header("Authorization", token)
        return redirected


class HubTerrain:
    def __init__(self, repo, revision, token):
        from huggingface_hub import HfApi, hf_hub_url
        from huggingface_hub.utils import HfHubHTTPError, build_hf_headers

        api = HfApi()
        try:
            info = api.dataset_info(repo, revision=revision, token=token, timeout=30,
                                        expand=["sha", "siblings"])
        except (HfHubHTTPError, OSError) as error:
            raise OSError(f"Could not open Hugging Face scoring dataset {repo} ({type(error).__name__}).") from None
        self._url = lambda name: hf_hub_url(repo, name, repo_type="dataset", revision=info.sha)
        self._headers = build_hf_headers(token=token)
        self._files = {file.rfilename for file in info.siblings}
        self._opener = build_opener(HubRedirect())
        self._arrays = {}
        self._manifest = self._read_json("manifest.json")
        if storage := self._manifest.get("bucket_storage"):
            bucket = storage["bucket"]
            prefix = storage["prefix"].strip("/") + "/"
            try:
                bucket_files = {
                    file.path.removeprefix(prefix) for file in api.list_bucket_tree(
                        bucket, prefix=prefix.rstrip("/"), recursive=True, token=token
                    ) if file.path.startswith(prefix)
                }
            except (HfHubHTTPError, OSError) as error:
                raise OSError(f"Could not open Hugging Face scoring bucket {bucket} ({type(error).__name__}).") from None
            dataset_url = self._url
            self._url = lambda name: (
                f"{api.endpoint}/buckets/{quote(bucket)}/resolve/{quote(prefix + name)}"
                if name in bucket_files and name != "manifest.json" else dataset_url(name)
            )
            self._files.update(bucket_files)

    def exists(self, name):
        return name in self._files

    @contextmanager
    def _request(self, name, byte_range=None):
        if not self.exists(name):
            raise FileNotFoundError(name)
        request = Request(self._url(name), headers={"Accept-Encoding": "identity"})
        if token := self._headers.get("authorization"):
            request.add_unredirected_header("Authorization", token)
        if byte_range is not None:
            request.add_header("Range", f"bytes={byte_range[0]}-{byte_range[1]}")
        try:
            with self._opener.open(request, timeout=30) as response:
                yield response
        except (OSError, HTTPException) as error:
            reason = f"http-{error.code}" if isinstance(error, HTTPError) else type(error).__name__
            raise HubReadError(f"Could not read {name} from Hugging Face ({reason}).", reason) from None

    def _read_json(self, name):
        with self._request(name) as response:
            return json.load(response)

    def read_json(self, name):
        return self._manifest if name == "manifest.json" else self._read_json(name)

    def read_range(self, name, start, end):
        with self._request(name, (start, end)) as response:
            size = end - start + 1
            if response.status == 206 and response.headers.get("Content-Range", "").startswith(f"bytes {start}-{end}/"):
                data = response.read(size)
            elif response.status == 200 and end < int(response.headers.get("Content-Length", 0)) <= 1_048_576:
                # Small files stored directly in Git may be served without ranges.
                data = response.read(end + 1)[start:]
            else:
                raise HubReadError(
                    f"Hugging Face did not serve the requested byte range for {name}.", "range-unavailable"
                )
            if len(data) != size:
                raise HubReadError(f"Incomplete byte range for {name}.", "range-incomplete")
            return data

    def load(self, name):
        if name not in self._arrays:
            self._arrays[name] = RemoteArray(self, f"{name}.npy")
        return self._arrays[name]


class RemoteArray:
    def __init__(self, store, name):
        self._store = store
        self._name = name
        prefix = store.read_range(name, 0, 9)
        version = np.lib.format.read_magic(io.BytesIO(prefix))
        if version == (1, 0):
            header_size = struct.unpack("<H", prefix[8:])[0]
            start = 10
            read_header = np.lib.format.read_array_header_1_0
        elif version == (2, 0):
            header_size = struct.unpack("<I", store.read_range(name, 8, 11))[0]
            start = 12
            read_header = np.lib.format.read_array_header_2_0
        else:
            raise ValueError(f"Unsupported NPY version {version} for {name}.")
        if header_size > 10_000:
            raise ValueError(f"NPY header is too large for {name}.")
        header = store.read_range(name, start, start + header_size - 1)
        self.shape, fortran_order, self.dtype = read_header(io.BytesIO(struct.pack(
            "<H" if start == 10 else "<I", header_size
        ) + header))
        if fortran_order or self.dtype.hasobject or not self.shape:
            raise ValueError(f"Expected a row-major numeric or string array for {name}.")
        self._offset = start + header_size
        self._row_shape = self.shape[1:]
        self._row_bytes = self.dtype.itemsize * int(np.prod(self._row_shape))
        self._column = None

    @property
    def ndim(self):
        return len(self.shape)

    def __len__(self):
        return self.shape[0]

    def _rows(self, start, stop):
        shape = (max(0, stop - start), *self._row_shape)
        if stop <= start:
            values = np.empty(shape, dtype=self.dtype)
        else:
            data = self._store.read_range(self._name, self._offset + start * self._row_bytes,
                                          self._offset + stop * self._row_bytes - 1)
            values = np.frombuffer(data, dtype=self.dtype).reshape(shape)
        return values if self._column is None else values[:, self._column]

    def __getitem__(self, index):
        if isinstance(index, tuple):
            rows, column = index
            if rows == slice(None):
                view = copy.copy(self)
                view.shape = self.shape[:1]
                view._column = column
                return view
            return self[rows][..., column]
        if isinstance(index, slice):
            start, stop, step = index.indices(len(self))
            if step == 1:
                return self._rows(start, stop)
            index = np.arange(start, stop, step)
        if isinstance(index, (int, np.integer)):
            if index < 0:
                index += len(self)
            if not 0 <= index < len(self):
                raise IndexError(index)
            return self._rows(index, index + 1)[0]

        rows, inverse = np.unique(np.asarray(index, dtype=np.intp), return_inverse=True)
        if not len(rows):
            return self._rows(0, 0)
        values = np.empty((len(rows), *self.shape[1:]), dtype=self.dtype)
        # Merge nearby rows to keep filtered scoring from making one request per cell.
        boundaries = np.flatnonzero(np.diff(rows) > 16) + 1
        for start, stop in zip(np.r_[0, boundaries], np.r_[boundaries, len(rows)]):
            batch = rows[start:stop]
            first = int(batch[0])
            values[start:stop] = self._rows(first, int(batch[-1]) + 1)[batch - first]
        return values[inverse]
