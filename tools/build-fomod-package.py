"""Write the installer XML shared by the versioned moon color builders."""
from pathlib import Path
import xml.etree.ElementTree as ET


def write_installer_xml(tree: ET.ElementTree, path: Path) -> None:
    """Write UTF-8 XML with a declaration compatible with Vortex validation."""
    with path.open("wb") as output:
        # Vortex strips only double-quoted encodings before transcoding to UTF-16.
        output.write(b'<?xml version="1.0" encoding="utf-8"?>\n')
        tree.write(output, encoding="utf-8", xml_declaration=False)
