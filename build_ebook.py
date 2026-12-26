import datetime
import re
from collections.abc import MutableSequence, Sequence
from pathlib import Path

import click
from ebooklib import epub

from ebook_info import (
    PieceType,
    add_cover,
    add_metadata,
    add_piece,
    add_stylesheet,
    create_front_matter,
    create_piece_content,
)
from ebooklib_patch import write_epub
from issue_info import IssueInfo, get_issue_info
from pdf_info import write_pdf


def _avatar_path_to_author_img_src(path: Path) -> str:
    """Get the ebook path to the author avatar given the path to the avatar."""
    m = re.search(r"(\d+)", path.stem)
    if not m:
        raise RuntimeError(f"Expected the avatar path {path} to start with a number")
    return f"{m.group(0)}-author.jpg"


def create_content(
    info: IssueInfo,
    ebook_chs: MutableSequence[epub.EpubItem],
    copyright_year: int,
) -> None:
    """Create ebook content.

    Content is created and added in-place to ebook_chs.

    :param info: Information about the issue.
    :param ebook_chs: List of previously-added items.
    :param copyright_year: Copyright year for the ebook (i.e. when it'll be released).
    """
    for piece_path, _, title, bio_path, author, avatar_path in info.piece_info():
        piece_type = (
            PieceType.Poem
            if "poem" in str(piece_path)
            else (
                PieceType.Reprint
                if "reprint" in str(piece_path)
                else PieceType.Original
            )
        )

        content = create_piece_content(piece_path, piece_type, author, copyright_year)

        add_piece(
            title,
            content,
            author,
            _avatar_path_to_author_img_src(avatar_path),
            bio_path,
            ebook_chs,
        )


def add_images(
    book: epub.EpubBook,
    avatar_paths: Sequence[Path],
) -> None:
    """Add image files to the ebook.

    :param book: Book to add metadata to.
    :param avatar_paths: Paths to the authors' avatars.
    """
    for avatar_path in avatar_paths:
        book.add_item(
            epub.EpubImage(
                uid=avatar_path.stem,
                file_name=avatar_path.name,
                media_type="image/jpeg",
                content=avatar_path.read_bytes(),
            )
        )


@click.command()
@click.option(
    "--content-path",
    help="Path to the content files",
    type=click.Path(file_okay=False, path_type=Path),
)
@click.option(
    "--copyright-year",
    help="Year in which the issue will be marked as copyrighted, in the format YYYY",
    type=click.DateTime(["%Y"]),
)
def build_ebook(content_path: Path | None, copyright_year: datetime.datetime | None):
    """Build Small Wonders issue ebook."""
    root_path = Path(__file__).parent
    if not content_path:
        content_path = root_path / "content"
    if copyright_year:
        copyright_year = copyright_year.year
    else:
        copyright_year = datetime.datetime.now(datetime.UTC).year

    front_matter = ["0a-about.md", "0b-cover-artist.md", "0c-keyhole.md"]
    front_matter_titles = [
        "Title Page & Copyright",
        "About the Cover Artist",
        "Thru the Keyhole",
    ]
    front_matter_paths = [content_path / fn for fn in front_matter]

    stylesheet_path = root_path / "epub_stylesheet.css"

    info = get_issue_info(content_path)

    book = epub.EpubBook()

    add_metadata(
        book,
        f"Small Wonders Issue {info.issue_num}",
        info.editors,
        info.author_names,
        info.description,
        info.issue_num,
    )

    # Set stylesheet
    css = add_stylesheet(book, stylesheet_path)

    cover = add_cover(book, info.cover_path, title="Cover")

    ebook_chs = []  # Keep track of what we're adding to the ebook

    # Add NCX and nav
    book.add_item(epub.EpubNcx())
    nav = epub.EpubNav(title="Table of Contents")
    ebook_chs.append(nav)

    create_front_matter(front_matter_paths, front_matter_titles, ebook_chs)
    create_content(info, ebook_chs, copyright_year)

    # Add CSS to each ebook chapter and add the chapter to the book
    for ch in ebook_chs:
        ch.add_item(css)
        book.add_item(ch)

    add_images(book, info.avatar_paths)

    full_contents = [cover] + ebook_chs

    book.spine = list(full_contents)
    book.toc = list(full_contents)

    write_epub(f"Small Wonders Magazine Issue {info.issue_num}.epub", book)
    write_pdf(
        info, Path(f"Small Wonders Magazine Issue {info.issue_num}.pdf"), copyright_year
    )


if __name__ == "__main__":
    build_ebook()
