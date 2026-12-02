/* Read an already-open Chaoxing graded result frame. No navigation or requests. */
(function collectReviewedQuiz(doc, identity) {
  if (!/\/selectWorkQuestionYiPiYue\/?$/.test(doc.location.pathname)) {
    throw new Error("Open the completed, graded result before collecting questions.");
  }
  const clean = value => String(value || "").replace(/\s+/g, " ").trim();
  if (!clean(identity?.course) || !clean(identity?.section)) {
    throw new Error("Course and section must match the current course outline.");
  }
  function isShown(element) {
    if (typeof element.checkVisibility === "function") {
      return element.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true });
    }
    const view = doc.defaultView;
    for (let node = element; node; node = node.parentElement) {
      if (node.hidden) return false;
      const style = view?.getComputedStyle(node);
      if (style && (style.display === "none" || ["hidden", "collapse"].includes(style.visibility)
        || style.opacity === "0" || style.contentVisibility === "hidden")) return false;
    }
    return true;
  }
  const shown = (root, selector) => Array.from(root.querySelectorAll(selector)).filter(isShown);
  function renderedText(node) {
    if (!node) return "";
    if (!doc.defaultView || !node.childNodes) return node.innerText || "";
    if (node.nodeType === 3) return node.nodeValue.replace(/\s+/g, " ");
    if (node.nodeType !== 1) return "";
    const display = doc.defaultView.getComputedStyle(node).display;
    if (display !== "contents" && !isShown(node)) return "";
    if (node.tagName === "BR") return "\n";
    const content = Array.from(node.childNodes, renderedText).join("");
    return /^(?:block|list-item|table|flex|grid|flow-root)/.test(display) ? "\n" + content + "\n" : content;
  }
  const shownText = (root, selector) => clean(renderedText(shown(root, selector)[0]));
  const hiddenAnswer = /^(?:(?:本题|该题|老师|教师|系统|平台)?(?:暂未|暂不|尚未|仍未|未|不)(?:公开|公布|显示|展示|开放|提供|发布|设置|可见|可查看)(?:本题)?(?:标准答案|正确答案|答案)?|暂无(?:标准答案|正确答案|答案)?|仅教师可见|(?:标准答案|正确答案|答案)?已隐藏)$/;
  const publishedAnswer = value => {
    const key = clean(value);
    return key && !hiddenAnswer.test(key.replace(/[\s（）()【】。！!]/g, "")) ? key : null;
  };
  const pageText = renderedText(doc.body);
  const count = pageText.match(/题量\s*[:：]\s*(\d+)/);
  const attempt = pageText.match(/第\s*(\d+)\s*次作答/);
  const questions = shown(doc, ".TiMu").map(item => {
    const type = shownText(item, ".newZy_TItle");
    let stem = shownText(item, ".qtContent");
    if (type && stem.startsWith(type)) stem = stem.slice(type.length).trim();
    const options = shown(item, "ul.qtDetail > li").map(row => ({
      key: shownText(row, "i").replace(/[、.．]$/, ""),
      text: shownText(row, "a") || clean(renderedText(row))
    }));
    const printedKey = renderedText(item).match(/(?:^|\n)\s*正确答案\s*[:：][ \t]*([^\r\n]+)/);
    const score = shownText(item, ".answerScore .scoreNum, .scoreNum");
    return {
      stem, options, qtype_text: type,
      my_answer: shownText(item, ".myAnswer .answerCon"),
      correct: printedKey ? publishedAnswer(printedKey[1]) : null,
      score: /^\d+(\.\d+)?分?$/.test(score) ? parseFloat(score) : null,
      mark: shown(item, ".CorrectOrNot span")[0]?.className || null
    };
  });
  if (!questions.length || questions.some(question => !question.stem)) {
    throw new Error("Question text is incomplete; inspect the visible graded result.");
  }
  if (count && Number(count[1]) !== questions.length) {
    throw new Error("Captured question count differs from the result page.");
  }
  return {
    kind: "quiz-bank-capture", page: "selectWorkQuestionYiPiYue",
    course: clean(identity.course), section: clean(identity.section),
    section_title: clean(identity.section_title),
    work_id: clean(identity.work_id) || null,
    meta: { question_count: count ? Number(count[1]) : null, attempt: attempt ? Number(attempt[1]) : null },
    questions
  };
})
